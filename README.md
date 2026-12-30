# CIQ Automate

A locally running Streamlit desktop-style application for mapping site input files to the supplied six-sheet ROB Excel template.

## Run on macOS or Windows

Install Python 3.11 or 3.12. Launchers create a project-local .venv and install requirements on first run. Later launches use that environment directly.

### macOS

From Terminal in this folder, make the launcher executable once and run it:

    chmod +x run_mac.command
    ./run_mac.command

You can also open run_mac.command from Finder after setting its executable permission.

### Windows

Double-click run_windows.bat, or launch it from Command Prompt. It uses the Python Launcher (py) when available and falls back to python.

### Manual launch

The launchers both call run_app.py. You can also create and activate a venv yourself, install requirements.txt, then run:

    python run_app.py

The local Streamlit app opens in a browser. File reading, mapping, validation, and workbook generation happen on the same computer. No cloud service or external API is used. Internet access may be needed only for the first dependency installation; normal processing is local.

The mapping and workbook generation code is shared across both systems. Core package versions are pinned in requirements.txt; given the same input files and template, both launchers use the same mappings and write the same cell values and workbook structure.

## Workflow

1. Open **Upload & Process**.
2. Upload a CSV/XLSX/XLSB input file, or use the bundled sample.
3. Keep the bundled HAR, E2E, and ROB files selected, or upload replacement references.
4. Select **Validate and process**.
5. Review the validation report and output row counts.
6. Download the generated ROB workbook.

The workbook is generated from a copy of the ROB template. The app verifies that the six sheet names, headers, layout signature, and formula count are retained.

## Project structure

- app.py — Streamlit user interface and workflow.
- run_app.py — shared cross-platform environment bootstrap and launcher.
- run_mac.command / run_windows.bat — OS-specific shortcuts into the Python launcher.
- engine/reader.py — CSV, XLSX, XLSM, and XLSB readers.
- engine/reference_loader.py — HAR and E2E reference sheet loading.
- engine/mapper.py — field mapping, technology selection, and reference joins.
- engine/validator.py — validation findings and processing summary.
- engine/generator.py — template-based workbook writing and verification.
- engine/config.py — auditable field mapping configuration and pending rules.
- assets/ — supplied template, reference workbooks, and sample input.
- docs/source_findings.md — workbook inventory and reverse-engineering notes.

## Input fields

Required headers are site_code, circle_name, project, 2G, 4G, 5G, and Mplane IPV6. Project may be blank. Technology and Mplane values must be Y or N.

Y includes matching technology data from HAR; N omits it. The 2G fields are written to srbts, 4G node/cell fields to lnbts and lncel, and 5G node/cell fields to nrbts and nrcel. A base site and srbts row is written for each valid input site.

## Verified mappings and limits

Direct mappings and joins are listed in engine/config.py. Fields with no verified business rule are intentionally blank and appear as warnings in the app. These include the derived srbts_configuration value, ROB mask fields (E2E provides network/subnet fields rather than a verified mask conversion), and cases where multiple E2E OAM source values disagree.

For duplicate HAR Site Details rows, the app selects the row with the most populated network IDs among MRBTS ID, NRBTS ID, and LNBTS ID. Ties use total populated fields and then workbook row order.

The supplied sample sites are present in the HAR workbook. SON3691's selected HAR NSS ID matches one E2E row with 5G OAM and NG IPv6 planning values; its Mplane IPV6 flag is N, so those IPv6 values are intentionally left blank. JJR5256 has no E2E match. Both sites have all technology flags set to N, so no 2G/4G/5G payload rows are generated from the sample.

