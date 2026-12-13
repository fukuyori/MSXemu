"""Independent R15 CPU results measured from the authored ROM on openMSX 22.0."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile


def result_hash(data, case):
    assert len(data) == 131151
    ram = data[131087:]
    # First status/timing samples and undocumented internal BX after other
    # commands depend on phase. Compare the specified final CPU interface.
    status = ram[1] & (0x91 if case['cmd'] == 6 else 0x81)
    defined = bytearray(data[:131087])
    # SX/DX are nine-bit inputs. Their write-only reserved bits in the debugger
    # dump are excluded; x=512 tests the effective zero coordinate.
    defined[131073] &= 1
    defined[131077] &= 1
    defined += bytes([status])+ram[2:6]
    if case['cmd'] == 6:
        defined += ram[6:8]
    if case['cmd'] == 10:
        defined += ram[16:64]
    return hashlib.sha256(defined).hexdigest()


def cpu_tests(root, out, run):
    spec = importlib.util.spec_from_file_location('command_probe', root/'bench/vdp_command_probe.py')
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    fixture = json.loads((root/'tests/vdp-command-reference.json').read_text())
    reference_count = limit_count = 0
    for machine in (1, 2):
        for suite, hashes in fixture['suites'].items():
            capture = Path(tempfile.mkdtemp(prefix=f'command-cpu-{machine}-{suite}-', dir=out))/'capture'
            probe.generate(capture, suite)
            table = probe.cases(suite)
            assert len(hashes['reference']) == len(table)
            script = capture/'sigma.fs'
            script.write_text(script.read_text().replace('1 MACHINE !', f'{machine} MACHINE !'), encoding='utf-8')
            text = run([str(script.relative_to(root))], f'Cases: {len(table)}')
            assert '<0>' in text
            for i, case in enumerate(table):
                data = (capture/f'native-{i}.bin').read_bytes()
                assert data[131087+4] == 0, (machine, suite, i, 'transfer guard fired')
                expected = hashes['reference'][i]
                if case.get('early_stop'):
                    assert expected is None
                    expected = hashes['eager_stop_limit'][str(i)]
                    limit_count += 1
                else:
                    reference_count += 1
                assert result_hash(data, case) == expected, (machine, suite, i, case['name'])
    print(f'  CPU commands: {reference_count} reference cases; {limit_count} documented eager STOP cases', flush=True)
