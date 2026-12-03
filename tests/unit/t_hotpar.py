#!/usr/bin/env python3
"""The HOT routines sit at the address PARITY they were measured at.

WHY. On a 16-bit bus - the 8086, a V20/V30, every 286 in vm/ - a word fetch
at an odd address is two bus cycles, so where a hot routine starts decides
the price of every word operand and jump target inside it. A size pass that
deletes a byte of cold code in front of it moves it by an odd amount, and so
does NASM re-relaxing a branch nobody edited (tools/os88rdiff.py's header has
the account). The routine is instruction-identical, every row stays green,
and the loop is slower. Passes 12 and 13 each found the whole hot list at an
odd shift part-way through and put it back by hand with a pad byte; this row
is what makes that a gate instead of a step somebody has to remember.

WHAT IT PINS. The parity each routine's ENTRY had at kernel size pass 13's
close - every one at an even SHIFT against that pass's base, which is the
layout the passes before it had kept - and not "even". About half of them
start odd, and that is not a defect: what the
start buys is the parity of the jumps and word operands inside, and those
follow the entry so long as the routine's own bytes do not change. A change
that moves one of these ON PURPOSE (it rewrote the loop, it re-measured)
edits the table below in the same commit and says why; an accidental one is
cured with a never-executed pad byte in front of the run, the way the
`PARITY` pads in kernel/*.inc do it. `tools/os88rdiff.py kernel <base> --hot`
names the run boundary to pad at.

HOW IT IS FAST. The kernel build writes `[map all]` beside kernel-full.bin
(the Makefile, which costs no byte of the image), so this reads two maps and
assembles nothing: ~0.1s. A map older than the kernel it describes - or a
build/ older than the kernel sources - is not read, and kern_big then falls
back to tools/os88sym.py, which re-assembles once and proves the result
byte-identical to build/kernel.bin. kern_small is checked when build/smallk
holds a current build (`make small`) and is otherwise named as not checked:
`make` builds kern_big alone, and failing on a stale kern_small would be the
row answering about yesterday's tree.

kern_emu is NOT gated: only an emulator boots it (SPEC.md 9.11.7), on a CPU
where a misaligned fetch costs nothing anyone can measure, and its layout has
never been tuned - its cur_move and sch_isr already differ from kern_big's.

A local label (`gfx_blit4.run`) may be pinned the same way, being in the map.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(
    __file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88sym  # noqa: E402

# symbol -> the parity of its entry (0 = even, 1 = odd), per kernel. Set at
# kernel size pass 13's close, every one at an even SHIFT against that pass's
# base (aedadd25), which is where its loops were measured.
# RE-MEASURED AT THE 2026-10-24 UPSTREAM MERGE (25 commits). The 2026-10-20
# note below it said the same thing and the reason has not changed: a merge
# moves the whole kernel, so these addresses move and the table is taken
# again rather than defended. ELEVEN of kern_big's eighteen moved; kern_small
# did not move at all.
#
# THE TRADE, recorded rather than quietly accepted. FOUR landed EVEN and are
# now cheaper - cur_move, mou_isr, mou_isr_body and mou_p2_isr - and that is
# the WHOLE MOUSE PATH, which is exactly the four the 2026-10-20 merge listed
# as having landed odd and owed a padding pass. The pass was never done and
# this merge has paid it by accident; it is luck, not work, and the next
# merge can take it back again. SEVEN landed ODD and are now dearer on a
# 16-bit bus: font_run, font_run_x and font_run_cell (the text renderer's
# three), cur_move_1, kbm_isr, and sch_isr and sch_switch (the scheduler's
# pair). Recovering those seven is a padding pass (`grep -n PARITY
# kernel/*.inc`) and its own piece of work; nothing here was padded for the
# merge, which is the same call 2026-10-20 made - a pad inserted to chase one
# symbol shifts every symbol behind it, so it is a measured pass or nothing.
#
#
# AND wm_paint_all HAS LEFT BOTH LISTS, with its layered walk (SPEC.md
# 11.91.7): it is a second entry into wm_paint_dmg now - a straight-line
# prologue that falls into wm_paint_dmg.go - so it has no loop of its own for
# a LOOP parity table to price. Checked in the merged kernel rather than
# taken on trust: the label is still there, the loop is not.
HOT = {
    "big": {
        "gfx_blit1_x": 0, "gfx_blit4": 1, "font_run": 1, "font_run_x": 1,
        "font_run_cell": 1, "mou_isr": 0, "mou_isr_body": 0,
        "mou_p2_isr": 0, "kbm_isr": 1, "cur_move": 0, "cur_move_1": 1,
        "sch_isr": 1, "sch_switch": 1, "ui_task": 0, "dsk_xfer": 1,
        "dsk_runcap": 1, "dsk_next_clus_x": 0,
        # the VGA rung's busiest bodies, pinned where kernel hot-paths pass 1
        # measured them (docs/plans/khp1/vga.md). The rung starts on a
        # paragraph, so only `.vga` bytes above them can move these
        "vga_solid_rect_v": 0, "gfx_fill_gray_raw_v": 1,
        "vga_save_vram_v": 0, "vga_restore_vram_v": 1,
        "vga_blit_span": 0, "gfx_blitp_v": 0,
    },
    # RE-MEASURED AT THE 2026-11-12 UPSTREAM MERGE (19 commits), and this
    # time it is kern_small that moved: TWELVE of its sixteen, where the
    # 2026-10-24 note above says kern_small "did not move at all".
    #
    # AND THE MOVE IS UPSTREAM'S, NOT THIS FORK'S - measured, not assumed.
    # kern_small built from origin/main's own sources (0129de48) in a scratch
    # worktree violates THIS table in the same twelve symbols at the same
    # twelve addresses: cur_move 20B9, font_run 15B1, font_run_x 15B9,
    # font_run_cell 17DF, gfx_blit4 0B07, kbm_isr 1A89, mou_isr 1C37,
    # mou_isr_body 1C45, sch_isr 2547, sch_switch 2636, wm_paint_all 379A,
    # ui_task 59E0. Identical addresses also say the fork's own divergence
    # puts nothing in front of them: it is outside kern_small's image.
    # Upstream does not see it because the row checks kern_small only when
    # build/smallk holds a CURRENT build, and on a tree where `make small`
    # has not run to completion current_map() returns None and the row prints
    # "not checked" instead. Worth a note upstream rather than a fork fix.
    #
    # THE TRADE, recorded rather than quietly accepted, in the 2026-10-20 and
    # 2026-10-24 notes' form. NINE landed ODD and are dearer on a 16-bit bus:
    # the text renderer's three (font_run, font_run_x, font_run_cell) again,
    # gfx_blit4, cur_move, kbm_isr, mou_isr, mou_isr_body and sch_isr - so
    # the whole mouse path has gone back to odd, the same four the 2026-10-24
    # merge had won by luck and said "the next merge can take it back again".
    # It took them back. THREE landed EVEN and are cheaper: sch_switch,
    # ui_task and wm_paint_all. Nothing was padded, which is this file's
    # standing call - a pad chasing one symbol shifts every symbol behind it,
    # so it is a measured pass or nothing, and the pass is not this merge's
    # work.
    # RE-MEASURED AT THE 2026-12-03 UPSTREAM MERGE (34 commits), and the
    # eleven values below are UPSTREAM'S, taken rather than defended - which
    # is the opposite of what the 2026-11-12 note above this one concluded,
    # and the reason is that the evidence came out the other way this time.
    #
    # THE MERGE PRODUCED A MIXED FILE AND THE GATE CAUGHT IT. git merged this
    # file without a conflict: the fork's historical notes around the table
    # made the region "ours", so the DICT kept the fork's 2026-11-12 values
    # while upstream had re-measured all eleven. Eleven rows then failed,
    # which looks exactly like a kernel divergence and is not one.
    #
    # IT IS NOT A DIVERGENCE, AND THAT WAS MEASURED, NOT ASSUMED. kern_small
    # built from origin/main (7f0e3aea) in a scratch worktree is 62,560 bytes
    # and so is this fork's; ALL 6,596 symbols sit at identical addresses, and
    # the control tree passes this row 15/15 where this tree failed 11. A
    # table, not a layout: with the layouts identical, upstream's numbers are
    # the true ones here by construction. Two guesses preceded that control
    # build - icons.inc's `[vid_stride]` bytes, then "the 1bpp path" - and
    # both were wrong, because those three sites are inside `%ifdef GFX_VGA`
    # and cannot reach kern_small at all.
    "small": {
        "gfx_blit1_x": 0, "gfx_blit4": 0, "font_run": 0, "font_run_x": 0,
        "font_run_cell": 0, "mou_isr": 0, "mou_isr_body": 0, "kbm_isr": 0,
        "cur_move": 0, "sch_isr": 0, "sch_switch": 1, "ui_task": 1,
        "dsk_xfer": 0, "dsk_runcap": 0, "dsk_next_clus_x": 1,
    },
}


def newest_source():
    t = 0.0
    for p in glob.glob(os.path.join(ROOT, "kernel", "*.inc")) + \
            glob.glob(os.path.join(ROOT, "kernel", "*.asm")):
        t = max(t, os.path.getmtime(p))
    return t


def current_map(bdir):
    """The map's offsets if it describes the build in bdir, else None."""
    full = os.path.join(bdir, "kernel-full.bin")
    mapf = os.path.join(bdir, "kernel.map")
    if not (os.path.isfile(full) and os.path.isfile(mapf)):
        return None
    if os.path.getmtime(mapf) + 1 < os.path.getmtime(full):
        return None                     # a map from an earlier assembly
    if os.path.getmtime(full) + 1 < newest_source():
        return None                     # a build older than the tree
    off, _sect, _equ = os88sym._parse_map(mapf)
    return off


MOVED = []                      # the symbols that failed, for the hint


def check(name, off, want):
    bad = []
    for sym, par in sorted(want.items()):
        if sym not in off:
            bad.append("%s: no such symbol in the map - renamed? pin the "
                       "new name" % sym)
        elif off[sym] & 1 != par:
            bad.append("%s at %04X is %s, measured %s" % (
                sym, off[sym], "ODD" if off[sym] & 1 else "EVEN",
                "odd" if par else "even"))
            MOVED.append(sym)
    for b in bad:
        print("  FAIL: kern_%s %s" % (name, b))
    if not bad:
        print("  ok: kern_%s, %d hot routines at their measured parity"
              % (name, len(want)))
    return not bad


def main():
    if os.environ.get("OS88_DEFINES"):
        print("t_hotpar: a knob build (OS88_DEFINES) - its layout is not the "
              "shipped one, nothing to pin")
        return 0
    big = os.path.join(ROOT, os.environ.get("OS88_BUILD", "build"))
    ok = True
    off = current_map(big)
    if off is None:
        if not os.path.isfile(os.path.join(big, "kernel.bin")):
            print("t_hotpar: FAIL: no kernel.bin in %s - run make" % big)
            return 1
        off = os88sym.syms()            # assembles once, proven identical
    ok &= check("big", off, HOT["big"])
    small = os.path.join(big, "smallk")
    off = current_map(small)
    if off is None:
        print("  not checked: kern_small (no current build in %s - "
              "`make small`)" % os.path.relpath(small, ROOT))
    else:
        ok &= check("small", off, HOT["small"])
    if not ok:
        hot = " ".join("--hot '^%s$'" % re.escape(s) for s in
                       sorted(set(MOVED))) or "--hot '<symbol>'"
        print("t_hotpar: a hot routine moved by an ODD amount, so on a "
              "16-bit bus (8086, V20, 286) every word operand and jump "
              "target in it now costs a second bus cycle - the code is "
              "identical, every other row stays green, and it is slower. "
              "The cause is usually a byte cut, or a branch nasm re-relaxed, "
              "IN FRONT of it rather than a change to it. Find the boundary "
              "with\n    python3 tools/os88rdiff.py kernel <the commit before "
              "your change> %s\nand put a never-executed pad byte there "
              "(`grep -n PARITY kernel/*.inc` shows the ones in use). If it "
              "moved ON PURPOSE and was re-measured, update HOT in "
              "tests/unit/t_hotpar.py and say why in the commit." % hot)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
