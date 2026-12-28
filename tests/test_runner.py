import math
import pytest
from labrunner import Oscilloscope, Runner, ResultStore, Sequence, SignalGenerator, SimulatedTransport
from labrunner.instruments import InstrumentError


def bench_pair(noise=0.0):
    bench = {"freq": 1e6, "amp": 1.0, "output": False}
    return (SignalGenerator("gen", SimulatedTransport("SIM,GEN", bench, latency=0, noise=noise)),
            Oscilloscope("scope", SimulatedTransport("SIM,SCOPE", bench, latency=0, noise=noise)))


async def test_scope_measures_generator_output():
    gen, scope = bench_pair()
    await gen.configure(2e6, 0.5)
    await gen.output(True)
    assert await scope.measure("vpp") == pytest.approx(1.0)
    assert await scope.measure("freq") == pytest.approx(2e6)


async def test_output_off_gives_no_signal():
    gen, scope = bench_pair()
    assert await scope.measure("vpp") == 0.0
    assert math.isnan(await scope.measure("freq"))


async def test_sweep_produces_every_measurement(tmp_path):
    gen, scope = bench_pair()
    store = ResultStore(tmp_path / "r.db")
    seq = Sequence.sweep("s", [1e6, 2e6], [0.5, 1.0], repeats=2, settle_s=0)
    res = await Runner(gen, scope, on_result=store.add).run(seq)
    assert len(res) == 2 * 2 * 2 * 2  # freqs x amps x repeats x quantities
    assert len(store.query("s")) == len(res)


async def test_output_is_switched_off_after_error():
    gen, scope = bench_pair()
    seq = Sequence.from_dict({"name": "bad", "steps": [{"freq_hz": 1e6, "amp_v": 1.0, "measure": ["phase"]}]})
    with pytest.raises(KeyError):
        await Runner(gen, scope, retries=0).run(seq)
    assert gen.t.bench["output"] is False


async def test_invalid_configuration_rejected():
    gen, _ = bench_pair()
    with pytest.raises(ValueError):
        await gen.configure(-1, 1)
    with pytest.raises(InstrumentError):
        await gen.t.write("BOGUS 1")
