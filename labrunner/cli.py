"""Command line: labrunner sequence.json [--db results.db] [--csv out.csv] [--visa GEN_RES SCOPE_RES]"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging

from .instruments import Oscilloscope, SignalGenerator, SimulatedTransport, VisaTransport
from .runner import Runner
from .sequence import Sequence
from .storage import ResultStore


async def _main(args) -> None:
    seq = Sequence.from_dict(json.load(open(args.sequence)))
    if args.visa:
        gen_t, scope_t = VisaTransport(args.visa[0]), VisaTransport(args.visa[1])
    else:
        bench = {"freq": 1e6, "amp": 1.0, "output": False}
        gen_t, scope_t = SimulatedTransport("SIM,SIGGEN,0,1.0", bench), SimulatedTransport("SIM,SCOPE,0,1.0", bench)
    gen, scope = SignalGenerator("gen", gen_t), Oscilloscope("scope", scope_t)
    store = ResultStore(args.db)
    try:
        print(await gen.identify(), "|", await scope.identify())
        results = await Runner(gen, scope, on_result=store.add).run(seq)
        print(f"{len(results)} measurements stored in {args.db}")
        if args.csv:
            store.export_csv(seq.name, args.csv)
    finally:
        store.close()
        await gen_t.close(); await scope_t.close()


def main() -> None:
    p = argparse.ArgumentParser(prog="labrunner")
    p.add_argument("sequence")
    p.add_argument("--db", default="results.db")
    p.add_argument("--csv")
    p.add_argument("--visa", nargs=2, metavar=("GEN", "SCOPE"))
    p.add_argument("-v", "--verbose", action="store_true")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING)
    asyncio.run(_main(a))
