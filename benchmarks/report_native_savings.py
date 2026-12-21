#!/usr/bin/env python3
"""Refresh the current native-archive section of Savings.md from verified CSVs."""
import csv
import json
from pathlib import Path
import statistics

HERE = Path(__file__).resolve().parent
PLAN = HERE / 'NativeSavingsPlan.csv'
NATIVE = HERE / 'NativeSavings.csv'
FAST = HERE / 'NativeSavingsFast.csv'
QUICK = HERE / 'NativeSavingsQuick.csv'
NSZ = HERE / 'NativeNszComparisons.csv'
PILOT_MANIFEST = HERE / 'ArchiveSamples.csv'
PILOT = HERE / 'NativePilotSavings.csv'
PILOT_FAST = HERE / 'NativePilotSavingsFast.csv'
PILOT_PS1_PLAN = HERE / 'NativePilotPS1Plan.csv'
PILOT_PS1 = HERE / 'NativePilotPS1.csv'
RIDGE_SPEED = HERE / 'RidgeRacerSpeed.json'
TARGET = HERE / 'Savings.md'
START = '<!-- native-savings:start -->'
END = '<!-- native-savings:end -->'


def rows(path):
    if not path.exists():
        return []
    with path.open(newline='') as fp:
        return list(csv.DictReader(fp))


def pct(size, archive):
    return 100 * (1 - archive / size)


def mib(size):
    amount = size / (1 << 20)
    return f'{amount:,.3f}' if amount < 1 else f'{amount:,.2f}' if amount < 10 else f'{amount:,.1f}'


def make():
    plan = rows(PLAN)
    native = rows(NATIVE)
    fast = rows(FAST)
    quick = rows(QUICK)
    nsz = rows(NSZ)
    systems = list(dict.fromkeys(r['system'] for r in plan))
    lines = [START, '## Current native TPAK survey', '',
             'These are **independent TPAK 0.6.0-alpha.1 archives** made from full files. '
             'Each `pack` verified its archive; the runner then unpacked it and checked '
             'every restored SHA-256. Results use the supplied file size as the baseline, '
             'including NSZ, CSO and CHD where those are the supplied formats. '
             'The runner supplied each CSO directly to `pack`; its default `auto` '
             'profile expanded the file to XISO internally. TPAK restores NSP from NSZ and XISO '
             'from Stellar CSO. The PlayStation CHDs '
             'were manually extracted to BIN/CUE before packing and are a comparison '
             'experiment, not an automatic TaterPak input transform.', '',
             'Mean is the arithmetic average of each game’s saving percentage. '
             'Weighted is `1 − sum(TPAK bytes) / sum(source bytes)` for the selected games. '
             'Negative savings and games that grew are included. These small samples '
             'describe the tested size range; they are not precise averages for every game '
             'in a system’s library. All amounts below are MiB (1,048,576 bytes).', '',
             '| Supplied input | Tested / eligible | Source MiB | TPAK MiB | Mean saved | Median | Weighted saved | Grew | Mode |',
             '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |']
    complete = []
    chosen = {}
    display = {'Switch NSZ': 'Switch NSZ → NSP',
               'Xbox Stellar CSO': 'Xbox Stellar CSO → XISO',
               'PlayStation 1 CHD': 'PlayStation 1 CHD → BIN/CUE (manual)'}
    incomplete = []
    for system in systems:
        planned = [r for r in plan if r['system'] == system]
        source_rows = quick if system in ('DS / DSi', '3DS') and any(
            r['system'] == system and r['verified'] == 'True' for r in quick) else (
            fast if system == 'Switch 2 NUP' or any(
                r['system'] == system and r['verified'] == 'True' for r in fast) else native)
        measured = [r for r in source_rows if r['system'] == system and r['verified'] == 'True']
        wanted = {r['relative_path'] for r in planned}
        measured = [r for r in measured if r['relative_path'] in wanted]
        if len(measured) < len(planned):
            incomplete.append((system, len(measured), len(planned)))
            continue
        original = sum(int(r['source_bytes']) for r in measured)
        packed = sum(int(r['archive_bytes']) for r in measured)
        savings = [pct(int(r['source_bytes']), int(r['archive_bytes'])) for r in measured]
        eligible = planned[0]['eligible_count']
        mode = measured[0]['mode']
        lines.append(f'| {display.get(system, system)} | {len(measured)} / {eligible} | '
                     f'{mib(original)} | {mib(packed)} | '
                     f'{statistics.mean(savings):.2f}% | {statistics.median(savings):.2f}% | '
                     f'{pct(original, packed):.2f}% | {sum(x < 0 for x in savings)} | {mode} |')
        complete.append(system)
        chosen[system] = measured
    if 'Wii WBFS' in complete:
        wii = [r for r in native if r['system'] == 'Wii WBFS' and r['verified'] == 'True']
        remaining = [r for r in wii if 'Wii Fit [RFNE01]' not in r['relative_path']]
        source = sum(int(r['source_bytes']) for r in remaining)
        packed = sum(int(r['archive_bytes']) for r in remaining)
        lines.extend(['', 'The Wii mean and weighted total include Wii Fit, whose verified '
                      'WBFS shrank by 98.04%. Four 1 MiB spot checks between 10% and 75% '
                      'of that supplied file contained only zero bytes. The other nine '
                      f'Wii files saved {pct(source, packed):.2f}% by total bytes. '
                      'The outlier remains in the fixed ten-game result above.'])
    lines.extend(['',
                  'The sample plan selected one file from each equal-count size stratum '
                  'with a fixed hash seed, before compression results were known. '
                  'The [plan](NativeSavingsPlan.csv) records each path, eligible count '
                  'and size cap. Large-file caps are 1 GiB for GameCube, Wii, 3DO, Xbox '
                  'and Switch, 512 MiB for 3DS, Xbox 360 and PlayStation CHD, 256 MiB '
                  'for DS, and 16 GiB for Switch 2. These limits exclude larger games '
                  'from the reported averages. The source library includes hacks, '
                  'translations and other non-retail files. All seven available 64DD '
                  'images were used. '
                  'The MSU-1 row uses one audio track from each of ten different folders; '
                  'it is a track average, not a complete-game average. Standard mode '
                  'uses the default 32-input neural model. Quick mode retains neural '
                  'trials on compressible blocks. Fast-load uses the same TPAK archive '
                  'format but skips neural codecs. Source files remained on the NAS; '
                  'large inputs were copied to private local scratch and removed after '
                  'verification. A separate [full-size NUP mode comparison](NupSpeed.md) '
                  'measures standard, quick and fast-load on the same two Switch 2 files, '
                  'including pack and unpack time.', '',
                  '[Native per-game bytes](NativeSavings.csv) · '
                  '[DS/3DS quick per-game bytes](NativeSavingsQuick.csv) · '
                  '[Fast-load per-game bytes](NativeSavingsFast.csv) · '
                  '[NSZ same-game bytes](NativeNszComparisons.csv) · '
                  '[Reproducible runner](native_savings.py) · '
                  '[NSZ comparison runner](compare_nsz.py) · '
                  '[Report generator](report_native_savings.py)', ''])
    pilot_manifest = rows(PILOT_MANIFEST)
    pilot_standard = {r['relative_path']: r for r in rows(PILOT) if r['verified'] == 'True'}
    pilot_fast = {r['relative_path']: r for r in rows(PILOT_FAST) if r['verified'] == 'True'}
    pilot_ps1_plan = rows(PILOT_PS1_PLAN)
    pilot_ps1 = {r['relative_path']: r for r in rows(PILOT_PS1) if r['verified'] == 'True'}
    fast_pilots = {'saturn', 'dreamcast', 'ps2'}
    pilot_groups = {}
    for sample in pilot_manifest:
        relative = f"{sample['system']}/{sample['file']}"
        source = pilot_fast if sample['system'] in fast_pilots else pilot_standard
        if relative in source:
            pilot_groups.setdefault(sample['system'], []).append(source[relative])
    ps1_measured = [pilot_ps1[r['relative_path']] for r in pilot_ps1_plan
                    if r['relative_path'] in pilot_ps1]
    if (len(pilot_manifest) == 42 and sum(map(len, pilot_groups.values())) == 42
            and len(pilot_ps1_plan) == len(ps1_measured) == 5):
        pilot_names = {
            'megadrive': 'Mega Drive / Genesis', 'sms': 'Master System',
            'gg': 'Game Gear', 'saturn': 'Saturn data ISO',
            'dreamcast': 'Dreamcast CDI', 'ps2': 'PlayStation 2 data ISO',
            'psp': 'PSP homebrew PBP', 'pce': 'PC Engine',
            'neogeo': 'Neo Geo P1 chip', 'a2600': 'Atari 2600',
            'a5200': 'Atari 5200', 'a7800': 'Atari 7800',
            'lynx': 'Atari Lynx', 'jaguar': 'Atari Jaguar',
        }
        grid = ['## Complete system grid', '',
                'All sizes are MiB. Source is the file content TPAK restores: '
                'for NSZ, Stellar CSO and manually extracted CHD inputs, it is '
                'NSP, XISO and BIN/CUE respectively. The NSZ, CHD and CSO columns '
                'show compressed versions of the same measured files where available. '
                'A positive “vs other” value means TPAK is smaller than that '
                'compressed format; a negative value means it is larger. '
                'Survey and pilot rows use different sampling methods, detailed below. '
                'Switch 2 remains opt-in despite its measured result.', '',
                '| System / tested input | Files | Source | NSZ | CHD | CSO | TPAK | Saved vs source | TPAK vs other | Mode |',
                '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |']
        def grid_line(label, measured, sample, source_key='source_bytes', other=None, other_bytes=0):
            source = sum(int(r[source_key]) for r in measured)
            packed = sum(int(r['archive_bytes']) for r in measured)
            alternatives = {other: mib(other_bytes)} if other else {}
            comparison = f'{pct(other_bytes, packed):+.2f}%' if other else '—'
            return (f'| {label} | {len(measured)} {sample} | {mib(source)} | '
                    f'{alternatives.get("NSZ", "—")} | {alternatives.get("CHD", "—")} | '
                    f'{alternatives.get("CSO", "—")} | {mib(packed)} | '
                    f'{pct(source, packed):.2f}% | {comparison} | {measured[0]["mode"]} |')
        nsz_comparisons = {r['relative_path']: r for r in nsz if r['verified'] == 'True'}
        compressed_inputs = {'Switch NSZ': 'NSZ', 'Xbox Stellar CSO': 'CSO',
                             'PlayStation 1 CHD': 'CHD'}
        for system, measured in chosen.items():
            other = compressed_inputs.get(system)
            other_bytes = sum(int(r['source_bytes']) for r in measured) if other else 0
            source_key = 'restored_bytes' if other else 'source_bytes'
            if system == 'Switch NSP' and all(r['relative_path'] in nsz_comparisons for r in measured):
                other = 'NSZ'
                other_bytes = sum(int(nsz_comparisons[r['relative_path']]['nsz_bytes'])
                                  for r in measured)
            grid.append(grid_line(display.get(system, system), measured, 'survey',
                                  source_key, other, other_bytes))
        grid.append(grid_line('PlayStation 1 BIN/CUE (from CHD)', ps1_measured,
                              'pilot', 'restored_bytes', 'CHD',
                              sum(int(r['source_bytes']) for r in ps1_measured)))
        for system, name in pilot_names.items():
            grid.append(grid_line(name, pilot_groups[system], 'pilot'))
        lines[1:1] = grid + ['']
        lines.extend(['### Additional verified full-file samples', '',
                      'These are independent archives made with the current native TPAK. '
                      'Each archive was verified and unpacked, and every restored SHA-256 '
                      'was compared with the file provided to pack. The 14 homebrew/demo systems '
                      'use the three fixed Internet Archive samples from '
                      '[ArchiveProfiles.md](ArchiveProfiles.md), including one reserved '
                      'title per system. Saturn, Dreamcast and PS2 use fast-load; the '
                      'others use standard. The five PS1 BIN/CUE pairs were extracted '
                      'from fixed CHDs before packing with standard mode. Their source '
                      'column measures the extracted BIN/CUE bytes. These small, '
                      'purpose-selected sets are real whole-file measurements but are '
                      'not population estimates for the systems.', '',
                      '| Tested input | Files | Source MiB | TPAK MiB | Mean saved | Median | Weighted saved | Grew | Mode |',
                      '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |'])
        def pilot_line(name, measured, mode, source_key):
            source = sum(int(r[source_key]) for r in measured)
            packed = sum(int(r['archive_bytes']) for r in measured)
            savings = [pct(int(r[source_key]), int(r['archive_bytes'])) for r in measured]
            return (f'| {name} | {len(measured)} | {mib(source)} | {mib(packed)} | '
                    f'{statistics.mean(savings):.2f}% | {statistics.median(savings):.2f}% | '
                    f'{pct(source, packed):.2f}% | {sum(x < 0 for x in savings)} | {mode} |')
        lines.append(pilot_line('PlayStation 1 BIN/CUE (from CHD)', ps1_measured,
                                'standard', 'restored_bytes'))
        for system, name in pilot_names.items():
            lines.append(pilot_line(name, pilot_groups[system],
                                    'fast-load' if system in fast_pilots else 'standard',
                                    'source_bytes'))
        ps1_chd = sum(int(r['source_bytes']) for r in ps1_measured)
        ps1_tpak = sum(int(r['archive_bytes']) for r in ps1_measured)
        lines.extend(['', f'The five source CHDs total {mib(ps1_chd)} MiB. Their '
                      f'TPAKs total {mib(ps1_tpak)} MiB, '
                      f'{pct(ps1_chd, ps1_tpak):.2f}% smaller than the CHDs; '
                      'the restored files are BIN/CUE pairs.'])
        if RIDGE_SPEED.exists():
            speed = json.loads(RIDGE_SPEED.read_text())
            ridge = next(r for r in ps1_measured
                         if Path(r['relative_path']).name == 'Ridge Racer (USA).chd')
            if (speed.get('verified') is True
                    and speed.get('source_chd_bytes') == int(ridge['source_bytes'])
                    and speed.get('restored_bytes') == int(ridge['restored_bytes'])
                    and speed.get('archive_bytes') == int(ridge['archive_bytes'])):
                lines.extend(['', 'A separate full-file [Ridge Racer timing](RidgeRacerSpeed.json) '
                              f'unpacked its {mib(speed["restored_bytes"])} MiB BIN/CUE pair '
                              f'from the standard TPAK in {speed["unpack_seconds"]:.1f} seconds '
                              'using eight threads, including archive verification and file publication.'])
        lines.extend(['', '[Pilot per-file results, standard](NativePilotSavings.csv) · '
                      '[pilot per-file results, fast-load](NativePilotSavingsFast.csv) · '
                      '[PS1 per-disc results](NativePilotPS1.csv) · '
                      '[PS1 fixed plan](NativePilotPS1Plan.csv) · '
                      '[reproducible pilot runner](pilot_savings.py)', ''])
    transformed = [s for s in ('Switch NSZ', 'Xbox Stellar CSO', 'PlayStation 1 CHD')
                   if s in chosen]
    if transformed:
        lines.extend(['### Supplied compressed formats', '',
                      'The restored size is the NSP, XISO or BIN/CUE content inside '
                      'TPAK. Savings compare archive size with the supplied NSZ, CSO '
                      'or CHD size; expansion itself is never counted as a saving.', '',
                      '| Supplied input | Files | Supplied MiB | Restored MiB | TPAK MiB | Saved versus supplied |',
                      '| --- | ---: | ---: | ---: | ---: | ---: |'])
        for system in transformed:
            measured = chosen[system]
            supplied = sum(int(r['source_bytes']) for r in measured)
            restored = sum(int(r['restored_bytes']) for r in measured)
            packed = sum(int(r['archive_bytes']) for r in measured)
            lines.append(f'| {system} | {len(measured)} | {mib(supplied)} | '
                         f'{mib(restored)} | {mib(packed)} | {pct(supplied, packed):.2f}% |')
        lines.append('')
    nsp = {r['relative_path']: r for r in native if r['system'] == 'Switch NSP' and r['verified'] == 'True'}
    nsz_map = {r['relative_path']: r for r in nsz if r['verified'] == 'True'}
    common = sorted(set(nsp) & set(nsz_map))
    if len(common) == 10:
        original = sum(int(nsp[k]['source_bytes']) for k in common)
        tpak = sum(int(nsp[k]['archive_bytes']) for k in common)
        compressed = sum(int(nsz_map[k]['nsz_bytes']) for k in common)
        relative_to_nsz = pct(compressed, tpak)
        comparison = (f'{abs(relative_to_nsz):.2f}% smaller than' if relative_to_nsz > 0
                      else f'{abs(relative_to_nsz):.2f}% larger than' if relative_to_nsz < 0
                      else 'the same size as')
        lines.extend(['### NSP versus NSZ on the same games', '',
                      'The ten selected NSPs were also compressed with NSZ 4.6.1 '
                      'at its default level 18 using `-K -V` to retain reconstruction '
                      'metadata and verify output. TPAK used Switch decryption with '
                      'user-provided keys and quick mode. The percentages are weighted '
                      'by the same ten original NSPs.', '',
                      '| Format | Total MiB | Saved versus NSP |',
                      '| --- | ---: | ---: |',
                      f'| NSP | {mib(original)} | — |',
                      f'| NSZ | {mib(compressed)} | {pct(original, compressed):.2f}% |',
                      f'| TPAK | {mib(tpak)} | {pct(original, tpak):.2f}% |', '',
                      f'Across these ten games, TPAK is {comparison} the NSZ total. '
                      'Individual results, including any '
                      'games where NSZ wins, are in the linked CSV files.', ''])
    else:
        lines.extend(['### NSP versus NSZ on the same games', '',
                      f'The verified same-game comparison is in progress: {len(common)} '
                      'of ten selected NSPs have both an NSZ and a TPAK result. '
                      'No combined average is published until all ten finish.', ''])
    checks = []
    for system in complete:
        f = {r['relative_path']: r for r in fast if r['system'] == system and r['verified'] == 'True'}
        q = {r['relative_path']: r for r in native if r['system'] == system and r['verified'] == 'True'
             and r['mode'] == 'quick'}
        common_paths = set(f) & set(q)
        if common_paths:
            quick_bytes = sum(int(q[k]['archive_bytes']) for k in common_paths)
            fast_bytes = sum(int(f[k]['archive_bytes']) for k in common_paths)
            checks.append((system, len(common_paths), fast_bytes, quick_bytes))
    if checks:
        lines.extend(['### Quick versus fast-load on matched games', '',
                      'These smaller matched subsets isolate the codec-mode difference '
                      'on the same supplied files. They are checks, not a second '
                      'system-wide average.', '',
                      '| Input | Matched files | Fast-load MiB | Quick MiB | Quick gain |',
                      '| --- | ---: | ---: | ---: | ---: |'])
        for system, count, fast_bytes, quick_bytes in checks:
            lines.append(f'| {system} | {count} | {mib(fast_bytes)} | {mib(quick_bytes)} | '
                         f'{pct(fast_bytes, quick_bytes):.2f}% |')
        lines.extend(['', 'Quick gain compares archive bytes on the matched files; '
                      'a negative value means quick produced a larger TPAK.', ''])
    if incomplete:
        progress = ', '.join(f'{name} {done}/{total}' for name, done, total in incomplete)
        lines.extend(['### Runs still in progress', '',
                      'These groups are excluded from the table until their fixed '
                      f'samples finish: {progress}.', ''])
    lines.extend(['The older temporary-pack figures below and revision 2 native '
                  '[performance results](Performance.md#space-saved-by-system) remain '
                  'historical measurements. They are not pooled with this survey.', END])
    return '\n'.join(lines)


if __name__ == '__main__':
    existing = TARGET.read_text()
    generated = make()
    if START in existing and END in existing:
        before, tail = existing.split(START, 1)
        _, after = tail.split(END, 1)
        TARGET.write_text(before + generated + after)
    else:
        title, after = existing.split('\n', 1)
        TARGET.write_text(title + '\n\n' + generated + '\n' + after)
