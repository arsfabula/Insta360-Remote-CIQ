#!/usr/bin/env python3
"""Read class fields straight out of an APK's dex - no decompiler.

The pre-record question (x5-protocol section 4.2, HANDOFF 6 dec.): the APK
holds message classes insta360.messages.StartPreRec / StopPreRecord-like and
their shapes are whatever those classes carry. This tool reads the dex binary
directly - header tables, every declared string, the fields of any named class
(names and types) - no decompiler needed. Measured on v2.37.5 (2026-12-06):
that APK is PACKER-PROTECTED - its header declares a 121-string stub with one
class while the zip member is 164 MB, and the message class names appear only
as plaintext inside the appended payload (offsets ~86-137 MB). The reader
therefore also NAMES the protection (selftest), which is the honest answer for
that file; it yields fields on any plain dex (an unpacked copy, an older APK).
(Field NUMBERS still come from the code or the kotlinx ADAPTER: this names the
fields, the decompile or the bench assigns the numbers.)

Format facts (Dalvik dex, little-endian): header 0x70 bytes, string_ids /
type_ids / class_defs as fixed tables after it; a string_data_item is uleb128
utf16-size then MUTF-8 bytes; a type_id_item is one string index; a
class_def_item is [type_idx, access, super_idx, interfaces_off, source_off,
annotations_off, class_data_off, static_values_off]; class_data is
uleb128 counts then fields/methods deltas, each field [field_idx, access],
the field idx addressing a field_id_item [class_idx, type_idx, name_idx].
--selftest proves the reader against this APK's own type table.

Usage:
    python tools/apk_dex_fields.py --apk <file.apk> --selftest
    python tools/apk_dex_fields.py --apk <file.apk> --class insta360.messages.StopPreRec ...
"""

import argparse
import sys
import zipfile


def uleb(data, p):
    v = 0
    shift = 0
    while True:
        b = data[p]
        p += 1
        v |= (b & 0x7F) << shift
        if not b & 0x80:
            return v, p
        shift += 7


class Dex:
    def __init__(self, data):
        self.d = data
        # offsets: magic[8] checksum[4] signature[20] file_size[4] header_size[4]
        # endian_tag[4] - the tag is at 0x28; 0x24 is the header size (0x70)
        if data[0:4] != b"dex\n" or int.from_bytes(data[40:44], "little") != 0x12345678:
            raise ValueError("not a little-endian dex")
        h = data
        # header table pairs are (size, off) in this order: string@0x38 type@0x40
        # field@0x50 class@0x60
        self.str_n, self.str_off = int.from_bytes(h[56:60], "little"), int.from_bytes(h[60:64], "little")
        self.type_n, self.type_off = int.from_bytes(h[64:68], "little"), int.from_bytes(h[68:72], "little")
        self.field_n, self.field_off = int.from_bytes(h[80:84], "little"), int.from_bytes(h[84:88], "little")
        self.class_n, self.class_off = int.from_bytes(h[96:100], "little"), int.from_bytes(h[100:104], "little")
        self._strings = {}

    def string(self, i):
        """string_data_item: uleb128 utf16 size, then MUTF-8 bytes.
        ASCII names read as-is; anything non-ASCII returns escaped hex."""
        if i in self._strings:
            return self._strings[i]
        off = int.from_bytes(self.d[self.str_off + 4 * i:self.str_off + 4 * i + 4], "little")
        _, p = uleb(self.d, off)                       # utf16 size, skipped
        # MUTF-8: read until NUL, honoring 2/3-byte sequences by continuation bits
        out = bytearray()
        while p < len(self.d) and self.d[p] != 0:
            out.append(self.d[p])
            p += 1
        s = bytes(out).decode("utf-8", "replace")
        self._strings[i] = s
        return s

    def types(self):
        return [self.string(int.from_bytes(self.d[self.type_off + 4 * i:self.type_off + 4 * i + 4], "little"))
                for i in range(self.type_n)]

    def type_to_idx(self):
        return {self.string(int.from_bytes(self.d[self.type_off + 4 * i:self.type_off + 4 * i + 4], "little")): i
                for i in range(self.type_n)}

    def _field(self, idx):
        f = self.d[self.field_off + 8 * idx:self.field_off + 8 * idx + 8]
        owner = int.from_bytes(f[0:2], "little")
        typ = int.from_bytes(f[2:4], "little")
        name = int.from_bytes(f[4:8], "little")
        return self.types()[owner], self.types()[typ], self.string(name)

    def class_fields(self, cls_descriptor):
        """instance and static fields of one class: [(name, type, is_static)]."""
        t2i = self.type_to_idx()
        want = t2i.get(cls_descriptor)
        if want is None:
            return None
        for c in range(self.class_n):
            # class_def_item is EIGHT u32s (32 bytes): class_idx, access,
            # super, interfaces_off, source_off, annotations_off,
            # class_data_off, static_values_off. A 24-byte stride silently
            # read the wrong classes (caught 2026-12-06 on the BlackDex
            # unpack: android.os.Build fields came back for a message enum).
            item = self.d[self.class_off + 32 * c:self.class_off + 32 * c + 32]
            if int.from_bytes(item[0:4], "little") != want:
                continue
            cdo = int.from_bytes(item[24:28], "little")
            out = []
            if cdo == 0:
                return out
            p = cdo
            sf, p = uleb(self.d, p)
            inf, p = uleb(self.d, p)
            dm, p = uleb(self.d, p)
            vm, p = uleb(self.d, p)
            idx = 0
            for n in range(sf):
                dlt, p = uleb(self.d, p)
                idx += dlt
                acc, p = uleb(self.d, p)
                owner, typ, name = self._field(idx)
                out.append((name, typ, True))
            idx = 0
            for n in range(inf):
                dlt, p = uleb(self.d, p)
                idx += dlt
                acc, p = uleb(self.d, p)
                owner, typ, name = self._field(idx)
                out.append((name, typ, False))
            return out
        return None


def selftest(dex, raw_len):
    ok = True

    def check(name, got, want):
        nonlocal ok
        good = got == want
        ok = ok and good
        print("%s %s   got %s want %s" % ("PASS" if good else "FAIL", name,
                                          got if not isinstance(got, (list, dict)) else "%d item(s)" % len(got), want))

    # header parse, checked against an independent read of the same words.
    # From offset 8: checksum[1], signature[5 words], file_size[6],
    # header_size[7], endian[8], ... string pair at [12,13], type [14,15],
    # field [18,19], class [22,23].
    h = dex.d
    import struct
    words = struct.unpack_from("<24I", h, 8)
    check("header_size is 0x70", words[7], 0x70)
    check("endian tag", words[8], 0x12345678)
    check("file_size matches the zip member", words[6], raw_len)
    check("string table parse", dex.str_n, words[12])
    check("type table parse", dex.type_n, words[14])
    check("field table parse", dex.field_n, words[18])
    check("class table parse", dex.class_n, words[22])
    # a well-formed dex defines every class's type inside the type table:
    # with the old 24-byte class_def stride this check fails loudly, on any
    # real dex it must stay 0.
    orphan = sum(1 for c in range(dex.class_n)
                 if int.from_bytes(h[dex.class_off + 32 * c:dex.class_off + 32 * c + 4], "little") >= dex.type_n)
    check("class_defs all point into the type table", orphan, 0)
    # string-table sanity: real app dexes DO carry control bytes in string
    # constants (regexes, format strings - literal 0x01-0x1F are legal
    # MUTF-8), so this is a ratio, not an invariant: a table parsed off
    # its rails is mostly garbage (measured on a real dex: ~2.5 % with
    # control bytes, on garbage offsets it would be near 100 %).
    import unicodedata
    ctrl = sum(1 for i in range(dex.str_n)
               if any(unicodedata.category(c) == "Cc" for c in dex.string(i)))
    print("INFO strings with control bytes: %d of %d (%.1f %%)"
          % (ctrl, dex.str_n, 100.0 * ctrl / max(dex.str_n, 1)))
    check("string pool mostly clean text", ctrl * 4 < dex.str_n, True)
    # protection probe: a real app dex declares thousands of types. This one
    # declares a stub's dozen while the member is hundreds of MB: the message
    # classes live in the appended payload, not in any table (measured 2026-12-06:
    # 121 strings / 1 class in the tables, "Linsta360/messages/StopPreRec;" seen
    # as plaintext only at offset 86 823 488).
    protected = dex.type_n < 1000 and raw_len > 50_000_000
    print("INFO protection: %s" % ("PACKED (stub tables + appended payload)"
                                   if protected else "plain dex"))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk", required=True,
                    help="APK (classes.dex read from the zip) or a bare .dex "
                         "(what a runtime unpack, e.g. BlackDex on a rooted "
                         "phone, produces)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--cls", action="append", default=[],
                    help="dotted class name, e.g. insta360.messages.StopPreRec (repeatable)")
    ap.add_argument("--grep", action="append", default=[],
                    help="list every declared string containing this text (repeatable)")
    args = ap.parse_args()
    with open(args.apk, "rb") as f:
        whole = f.read()
    if whole[0:4] == b"dex\n":
        raw, dex_name = whole, args.apk          # unpacked dex, read as-is
    else:
        z = zipfile.ZipFile(args.apk)
        dex_name = [n for n in z.namelist() if n.endswith(".dex")][0]
        raw = z.read(dex_name)
    dex = Dex(raw)
    print("dex: %s (%d strings, %d types, %d classes)" % (dex_name, dex.str_n, dex.type_n, dex.class_n))
    if args.selftest:
        sys.exit(selftest(dex, len(raw)))
    for dotted in args.cls:
        desc = "L" + dotted.replace(".", "/") + ";"
        fields = dex.class_fields(desc)
        if fields is None:
            print("\n%s: NOT in the type table" % dotted)
            continue
        print("\n%s: %d field(s)" % (dotted, len(fields)))
        for name, typ, is_static in fields:
            print("  %s %-28s %s" % ("static" if is_static else "", name, typ))
    for needle in args.grep:
        hits = sorted({dex.string(i) for i in range(dex.str_n) if needle in dex.string(i)})
        print("\nsearch %r: %d string(s)" % (needle, len(hits)))
        for s in hits:
            print("  " + s)


if __name__ == "__main__":
    main()
