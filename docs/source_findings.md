# Source workbook findings

## Input sample

sample_input.csv has two records and columns site_code, circle_name, project, 2G, 4G, 5G, and Mplane IPV6. Both sites are in circle HAR and all four flags are N. Project is blank for both rows and is treated as optional.

## E2E ATOM report

The XLSB contains Summary, SNOC_Dashboard, and ATOM Report_Overall. The detailed report has 176 columns and 15,413 data rows after its count row and header. Its site identifiers are SITE_ID and NSS_ID; it also includes IP planning fields for 2G/4G/5G.

The supplied input site codes do not directly match an E2E SITE_ID. SON3691's selected HAR NSS ID, INHR201218, matches one E2E row with 5G OAM and NG IPv6 planning values. Its Mplane IPV6 flag is N, so the app leaves those IPv6 values blank. JJR5256 has no E2E match. The app reports the unmatched site and only populates E2E fields when one distinct value can be established across matched rows.

## HAR RF+2G master

| Sheet | Data rows | Role |
|---|---:|---|
| Site Details | 1,517 | Site IDs, network IDs/names, NTP, TCE IP, release, sync |
| 4G cell | 6,857 | 4G node and cell parameters |
| 5G cell | 1,127 | 5G node and cell parameters |
| 2G Data | 299 | BSC/BCF, OMU signaling IP, TRX and LNADJG values |
| Data Check | 49 | Cross-sheet formulas showing Site ID/NSS ID lookups and cell-layer relationships |

Data Check formulas search 2G rows by Site ID or NSS ID, supporting the same 2G lookup in the app. HAR Site Details contains duplicate Site IDs; the selected record follows the user-confirmed most-complete-network-ID rule.

The supplied sample sites match HAR as follows:

| Site | Site Details | 4G cell rows | 5G cell rows | 2G Data |
|---|---:|---:|---:|---:|
| SON3691 | 2 | 3 | 3 | 0 |
| JJR5256 | 1 | 0 | 1 | 0 |

SON3691 has one MIMO and one 5G Site Details row. The 5G row has all three network IDs, so it wins the specified selection rule.

## ROB output template

The template has six worksheets in this order: site, srbts, lnbts, lncel, nrbts, nrcel. The app writes rows below existing headers and clears example body values while retaining sheet names, headers, styles, formatting, widths, freeze panes, merged cells, filters, conditional formatting, and formulas. New rows inherit a body-row style from the closest populated template sheet.

### Mapping groups

- site: input site_code, circle_name, and project.
- srbts: the selected HAR Site Details record supplies matching ID/name/release/sync/NTP fields. HAR 2G fields are populated only when input 2G=Y.
- lnbts and lncel: created only when input 4G=Y. The LNBTS row takes site_code, srbts_id, enodebid, and lnbts_name together from HAR Site Details columns A, E, G, and J respectively. The CSV selects the requested site and controls the 4G flag; E2E does not provide these four LNBTS values. Other LNBTS IP fields use the configured E2E planning mappings when a matching E2E row exists.
- nrbts and nrcel: created only when input 5G=Y, from HAR Site Details and 5G cell.
- E2E IP planning fields join by input site_code or selected HAR NSS ID. IPv6 mappings are gated by Mplane IPV6=Y.

## Known pending rules

- srbts_configuration is a template-specific formatted string with no source rule.
- E2E network/subnet fields do not establish how to populate ROB mask fields.
- The template has one common OAM address; separate E2E OAM values are used only when they agree.
- HAR NTP 1 IPV6 has no matching dedicated output field; the sample ROB srbts_ntp_1 uses an IPv4 value.
