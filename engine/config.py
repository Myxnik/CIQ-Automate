"""Auditable mappings from the supplied source workbooks to the ROB template."""

APP_NAME = "ROB Automation"
TEMPLATE_SHEET_NAMES = ["site", "srbts", "lnbts", "lncel", "nrbts", "nrcel"]

INPUT_ALIASES = {
    "site_code": ["site_code", "site id", "site_id"],
    "circle_name": ["circle_name", "circle name"],
    "project": ["project", "project name"],
    "2G": ["2G"],
    "4G": ["4G"],
    "5G": ["5G"],
    "Mplane IPV6": ["Mplane IPV6", "Mplane IPv6", "M-Plane IPv6"],
}

# Source field names are preserved exactly as they appear in HAR or E2E.
# Mappings omitted here are intentionally left blank and listed in PENDING_RULES.
SITE_DETAILS_MAP = {
    "srbts_id": "MRBTS ID",
    "srbts_name": "MRBTS Name",
    "lcrid_update": "LCR Update",
    "release": "SW Version",
    "cabinet": "Cabinet",
    "srbts_sync": "BTS Sync",
    "endc_enabled": "ENDC(Y/N)",
    "netact_ip": "Netact IP",
    "srbts_ntp_1": "NTP 1 Server",
    "srbts_ntp_2": "NTP 2 Server",
    "enodebid": "LNBTS ID",
    "lnbts_name": "LNBTS Name",
    "lnbts_tce_ip": "TCEIP",
    "gnodebid": "NRBTS ID",
    "nrbts_name": "NRBTS Name",
}

LNBTS_MASTER_MAP = {
    "site_code": "Site ID",       # HAR Site Details column A
    "srbts_id": "MRBTS ID",       # HAR Site Details column E
    "enodebid": "LNBTS ID",       # HAR Site Details column G
    "lnbts_name": "LNBTS Name",   # HAR Site Details column J
}

TWO_G_MAP = {
    "srbts_bsc_id": "BSC ID",
    "srbts_bcf_id": "BCF ID",
    "srbts_ip_omusig": "Omu Sig IP",
    "srbts_number_of_trx_900": "All Trx - 900 Band",
    "srbts_pertrxpower_900": "All Trx Power - 900 Band",
    "srbts_number_of_trx_1800": "All Trx - 1800 Band",
    "srbts_pertrxpower_1800": "All Trx Power - 1800 Band",
    "LNADJG_BCCH": "LNADJG_BCCH",
    "LNADJG_CELL_ID": "LNADJG_CELL_ID",
    "LNADJG_NCC": "LNADJG_NCC",
    "LNADJG_BCC": "LNADJG_BCC",
    "LNADJG_LAC": "LNADJG_LAC",
    "LNADJG_RAC": "LNADJG_RAC",
    "LNADJG_MCC": "LNADJG_MCC",
    "LNADJG_MNC": "LNADJG_MNC",
}

FOUR_G_MAP = {
    "enodebid": "LNBTS ID",
    "lncel_sector": "Sector ID",
    "lncel_mcc": "MCC",
    "lncel_mnc": "MNC",
    "lncel_system": "Band",
    "lncel_frequency": "Frequency",
    "lncel_lcrid": "LCR ID",
    "lncel_operator": "Operator",
    "lncel_tac": "TAC",
    "lncel_bandwidth": "Bandwidth",
    "lncel_rootseqindex": "RSI",
    "lncel_phycellid": "PCI",
    "lncel_name": "Cell Name",
    "lncel_pmax": "Cell Power",
    "nbIoTMode": "nbIoTMode",
    "lnrelg_ci": "lnrelg_ci",
    "lnrelg_lac": "lnrelg_lac",
}

FIVE_G_MAP = {
    "gnodebid": "NRBTS ID",
    "nrcel_sector": "Sector ID",
    "nrcel_mcc": "MCC",
    "nrcel_mnc": "MNC",
    "nrcel_system": "Band",
    "nrcel_frequency": "NR Frequency",
    "nrcel_lcrid": "LCR ID",
    "nrcel_operator": "Operator",
    "nrcel_tac": "TAC",
    "nrcel_bandwidth": "Bandwidth",
    "nrcel_rootseqindex": "RSI",
    "nrcel_phycellid": "PCI",
    "nrcel_name": "Cell Name",
    "nrcel_pmax": "Cell Power",
    "nrcel_gscnorsspbcharfcn": "GSCN",
    "nrcel_grpid": "Group ID",
    "nrcel_rsSetId": "SET ID",
}

# E2E IP planning fields with clear semantic matches to ROB template fields.
# "subnet" is deliberately not mapped to a ROB "mask" field.
E2E_DIRECT_MAP = {
    "srbts_vlan_id_2g": "CODE_IP_SERVICE_PLANNING_2G_BTS_VLAN_IPV4",
    "srbts_ip_sbts_2g": "CODE_IP_SERVICE_PLANNING_2G_BTS_IP_IPV4",
    "srbts_ip_gw_sbts_2g": "CODE_IP_SERVICE_PLANNING_2G_BTS_GW_IPV4",
    "lnbts_vlan_id_4g_c": "CODE_IP_SERVICE_PLANNING_4G_S1C_VLAN_IPV4",
    "lnbts_ip_sbts_4g_c_ipv4": "CODE_IP_SERVICE_PLANNING_4G_S1C_IP_IPV4",
    "lnbts_ip_gw_sbts_4g_c_ipv4": "CODE_IP_SERVICE_PLANNING_4G_S1C_GW_IPV4",
    "lnbts_vlan_id_4g_u": "CODE_IP_SERVICE_PLANNING_4G_S1U_VLAN_IPV4",
    "lnbts_ip_sbts_4g_u_ipv4": "CODE_IP_SERVICE_PLANNING_4G_S1U_IP_IPV4",
    "lnbts_ip_gw_sbts_4g_u_ipv4": "CODE_IP_SERVICE_PLANNING_4G_S1U_GW_IPV4",
}

E2E_IPV6_MAP = {
    "srbts_ip_sbts_oam_ipv6": [
        "CODE_IP_SERVICE_PLANNING_2G_OAM_IP_IPV6",
        "CODE_IP_SERVICE_PLANNING_4G_OAM_IP_IPV6",
        "CODE_IP_SERVICE_PLANNING_5G_OAM_IP_IPV6",
    ],
    "srbts_ip_gw_sbts_oam_ipv6": [
        "CODE_IP_SERVICE_PLANNING_2G_OAM_GW_IPV6",
        "CODE_IP_SERVICE_PLANNING_4G_OAM_GW_IPV6",
        "CODE_IP_SERVICE_PLANNING_5G_OAM_GW_IPV6",
    ],
    "lnbts_ip_sbts_4g_c_ipv6": "CODE_IP_SERVICE_PLANNING_4G_S1C_IP_IPV6",
    "lnbts_ip_gw_sbts_4g_c_ipv6": "CODE_IP_SERVICE_PLANNING_4G_S1C_GW_IPV6",
    "lnbts_ip_sbts_4g_u_ipv6": "CODE_IP_SERVICE_PLANNING_4G_S1U_IP_IPV6",
    "lnbts_ip_gw_sbts_4g_u_ipv6": "CODE_IP_SERVICE_PLANNING_4G_S1U_GW_IPV6",
    "nrbts_vlan_id_5g_ng_c": "CODE_IP_SERVICE_PLANNING_5G_S1C_VLAN_IPV6",
    "nrbts_ip_sbts_5g_ng_c": "CODE_IP_SERVICE_PLANNING_5G_S1C_IP_IPV6",
    "nrbts_ip_gateway_5g_ng_c": "CODE_IP_SERVICE_PLANNING_5G_S1C_GW_IPV6",
    "nrbts_vlan_id_5g_ng_u": "CODE_IP_SERVICE_PLANNING_5G_S1U_VLAN_IPV6",
    "nrbts_ip_sbts_5g_ng_u": "CODE_IP_SERVICE_PLANNING_5G_S1U_IP_IPV6",
    "nrbts_ip_gateway_5g_ng_u": "CODE_IP_SERVICE_PLANNING_5G_S1U_GW_IPV6",
}

E2E_OAM_IPV4_MAP = {
    "srbts_vlan_id_oam": [
        "CODE_IP_SERVICE_PLANNING_2G_OAM_VLAN_IPV4",
        "CODE_IP_SERVICE_PLANNING_4G_OAM_VLAN_IPV4",
    ],
    "srbts_ip_sbts_oam_ipv4": [
        "CODE_IP_SERVICE_PLANNING_2G_OAM_IP_IPV4",
        "CODE_IP_SERVICE_PLANNING_4G_OAM_IP_IPV4",
    ],
    "srbts_ip_gw_sbts_oam_ipv4": [
        "CODE_IP_SERVICE_PLANNING_2G_OAM_GW_IPV4",
        "CODE_IP_SERVICE_PLANNING_4G_OAM_GW_IPV4",
    ],
}

# Fields that exist in the template but have no unambiguous source relation.
PENDING_RULES = [
    {
        "field": "srbts_configuration",
        "reason": "The template contains a formatted string, but the exact vendor/project token rules are not present in source data.",
    },
    {
        "field": "srbts_mask_*, lnbts_mask_*, nrbts_mask_*",
        "reason": "E2E supplies network and subnet values, but the ROB field names expect masks. No verified subnet-to-mask conversion rule was supplied.",
    },
    {
        "field": "srbts_ip_sbts_oam_ipv4/ipv6, srbts_ip_gw_sbts_oam_ipv4/ipv6, srbts_vlan_id_oam",
        "reason": "E2E has separate 2G, 4G, and 5G OAM fields; the template has one shared OAM field. Conflicting values are left blank and reported.",
    },
    {
        "field": "srbts_ntp_1 IPV6",
        "reason": "HAR has an NTP 1 IPV6 source field but the template has only one NTP 1 output column, whose examples use IPv4. It is not substituted.",
    },
]

TECH_FLAGS = {"2G": "2G", "4G": "4G", "5G": "5G"}
