"""The command line: `xen-tiv serve`, `xen-tiv osc` and `xen-tiv check-weights`."""

import argparse
from dataclasses import replace
from pathlib import Path

from xen_tiv.compare import Assumptions, report, write_csv
from xen_tiv.edo import N
from xen_tiv.osc_settings import OscSettings, load
from xen_tiv.osc_spec import listing


def _whole_from(least: int):
    def parse(text: str) -> int:
        value = int(text)
        if value < least:
            raise argparse.ArgumentTypeError(f"must be {least} or more")
        return value
    return parse


def _between(low: float, high: float):
    """A number above `low` and up to `high`."""
    def parse(text: str) -> float:
        value = float(text)
        if not low < value <= high:
            raise argparse.ArgumentTypeError(f"must be above {low:g} and at most {high:g}")
        return value
    return parse


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="xen-tiv", description="xen-TIV: the Tonal Interval Vector adapted to 31-EDO.")
    commands = parser.add_subparsers(dest="command", required=True)

    serve = commands.add_parser("serve", help="open the page: chords, progressions, sound, export")
    serve.add_argument("--port", type=int, default=57180, help="the page's port on this computer (default %(default)s)")
    serve.add_argument("--osc-send", metavar="HOST:PORT", help="send OSC there, this time only (see the page's Settings)")
    serve.add_argument("--osc-hear", type=int, metavar="PORT", help="hear OSC on this port, this time only")
    serve.add_argument("--no-osc", action="store_true", help="neither send nor hear OSC, this time only")

    site = commands.add_parser("site", help="write the page as plain files for a web host; Python then runs in the browser")
    site.add_argument("folder", type=Path, help="a new or empty folder")

    commands.add_parser("osc", help="print every OSC address")

    check = commands.add_parser(
        "check-weights", formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        help="derive the weights and compare the 12-tone ones with Bernardes' published ones",
        description="Derive TIV weights from the roughness of two-note intervals: for 12 tones, beside the "
                    "published weights and the listeners' ratings those were fitted to, then for 31. "
                    "Each option is an assumption of the method; change it and compare again.")
    d = Assumptions()
    check.add_argument("--partials", type=_whole_from(1), default=d.partials, metavar="COUNT",
                       help="how many harmonic overtones each note has, its fundamental included; "
                            "more overtones make more places where two notes beat or agree")
    check.add_argument("--falloff", type=_between(-1e-9, 10), default=d.falloff, metavar="POWER",
                       help="how fast overtones weaken: overtone k has amplitude 1/k^POWER "
                            "(0: all equally strong, 1: like a sawtooth, 2: much softer)")
    check.add_argument("--spread", type=_between(0, 1), default=d.spread, metavar="SHARE",
                       help="how much of its squared consonance the roughest interval loses; "
                            "it sets how far apart the intervals are pushed, not the order asked for")
    check.add_argument("--reference", type=_between(0, 20000), default=d.reference_hz, metavar="HZ",
                       help="the lower note of every interval; roughness depends on register, "
                            "and low intervals are rougher")
    check.add_argument("--steps", type=_whole_from(4), default=N, metavar="N",
                       help="the step count of the last table, in place of 31")
    check.add_argument("--csv", metavar="FILE", help="also write the numbers, unrounded, to this file")
    return parser


def _osc_settings(options: argparse.Namespace) -> OscSettings:
    """The settings kept, with what the command line says on top."""
    changes: dict = {"on": False} if options.no_osc else {}
    if options.osc_send:
        host, _, port = options.osc_send.rpartition(":")
        changes |= {"send_host": host or "127.0.0.1", "send_port": int(port)}
    if options.osc_hear:
        changes["hear_port"] = options.osc_hear
    return replace(load(), **changes)


def main() -> None:
    parser = _parser()
    options = parser.parse_args()
    if options.command == "serve":
        from xen_tiv.server import serve

        try:
            settings = _osc_settings(options)
        except ValueError as problem:
            parser.error(str(problem))
        serve(options.port, settings)
        return
    if options.command == "site":
        from xen_tiv.site import build

        try:
            build(options.folder)
        except ValueError as problem:
            parser.error(str(problem))
        print(f"written to {options.folder}")
        return
    if options.command == "osc":
        print(listing(load()))
        return
    assumed = Assumptions(options.partials, options.falloff, options.spread, options.reference)
    print(report(assumed, options.steps))
    if options.csv:
        write_csv(options.csv, assumed, options.steps)
        print(f"\nwritten to {options.csv}")
