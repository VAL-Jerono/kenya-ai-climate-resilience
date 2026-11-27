"""
khs_semantics.py  --  Semantic mappings, lineages, and audit registers for the 2023/24 Kenya Housing Survey (KHS).

Compatible with the corrected extraction notebook (DATA_EXTRACTION_named.ipynb)
and the corrected master file (Master/master_dirty.parquet) with 549 columns.
"""
import re, csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DICT_PATH = ROOT / "Master" / "column_dictionary.csv" if (ROOT / "Master" / "column_dictionary.csv").exists() else ROOT / "column_dictionary.csv"

KEY_RAW, KEY_NEW = "interview__key", "household_unique_key"
WEIGHT_RAW, WEIGHT_NEW = "hhweight", "survey_weight"
COUNTY_RAW, COUNTY_NEW = "a01", "county_code"

# Direct canonical aliases for survey codes to corrected master column names
SURVEY_ALIASES = {
    # identifiers & design
    "interview__key": "household_unique_key",
    "interview__id":  "household_interview_id",
    "a01":            "county_code",
    "countycode":     "county_code_str",
    "hhweight":       "survey_weight",
    "a07_1":          "residence_stratum_code",
    "serial":         "hh_serial_number",
    "is_urban":       "is_urban_household",

    # affordability
    "k05":            "tenant_monthly_rent_ksh",
    "k02":            "household_raw__k02",
    "c14_1":          "household_raw__c14_1",
    "k21":            "household_raw__k21",
    "g02":            "household_raw__g02",
    "g03":            "household_raw__g03",
    "g01a":           "household_raw__g01a",
    "g01a-k":         "household_raw__g01a",
    "g01h":           "household_raw__g01h",

    # dwelling items & aggregates
    "d01":            "dwelling_units_reported",
    "d03":            "first_listed_dwelling_type_code",
    "d04":            "first_listed_dwelling_attachment_code",
    "d05":            "dwelling_has_electricity",
    "d06":            "dwelling_has_piped_water",
    "d07":            "dwelling_has_air_conditioning",
    "d08":            "dwelling_rooms_d08",
    "d08_1":          "dwelling_rooms_d08_1",
    "d09":            "dwelling_rooms_d09",
    "d10":            "dwelling_rooms_d10",
    "d11":            "dwelling_area_unit_code",
    "d11_1":          "dwelling_area_raw_value",
    "d11_2":          "dwelling_aggregate__dw_d11_2_unresolved",
    "dw_area_m2":     "first_dwelling_area_m2_assumed_units",
    "d12":            "household_tenure_priority_code",
    "dwelling_tenure_type": "household_tenure_priority_code",
    "d13":            "dwelling_aggregate__dw_d13_unresolved_sum",
    "d14":            "dwelling_floor_material_code",
    "d15":            "dwelling_wall_material_code",
    "d16":            "dwelling_roof_material_code",

    # land items & aggregates
    "i00":            "owns_land",
    "i01_3":          "land_acquisition_code_first",
    "i04":            "land_category_code_first",
    "i05":            "land_tenure_system_code_first",
    "i05_c":          "land_tenure_system_code_first",
    "i06":            "land_document_type_code_first",
    "i08":            "land_any_no_sell_right",
    "i08_c":          "land_any_no_sell_right",
    "i10":            "land_any_no_bequeath_right",
    "i10_c":          "land_any_no_bequeath_right",
    "i12":            "land_max_loss_likelihood_1to5",
    "i12_c":          "land_max_loss_likelihood_1to5",
    "lp_acq_code_first": "land_acquisition_code_first",
    "lp_category_code_first": "land_category_code_first",
    "lp_tenure_system_code_first": "land_tenure_system_code_first",
    "lp_doc_code_first": "land_document_type_code_first",
    "lp_any_no_sell_right": "land_any_no_sell_right",
    "lp_any_no_bequeath_right": "land_any_no_bequeath_right",
    "lp_max_loss_likelihood": "land_max_loss_likelihood_1to5",
    "lp_any_loss_risk": "land_any_loss_risk",

    # roster / individual aggregates
    "hh_size":        "hh_roster_count",
    "n_female":       "num_female_members",
    "n_children":     "num_children_under15",
    "n_elderly":      "num_members_age_65plus",
    "n_working_age":  "num_working_age_15to64",
    "n_adults":       "num_adults_18plus",
    "any_disability": "any_member_with_disability",
    "mean_age":       "mean_age_members_valid_age_0to110",
    "female_headed":  "is_female_headed_hh",
    "n_currently_schooling": "num_members_currently_in_school",

    # services
    "c01_1":          "household_raw__c01_1",
    "c01_4":          "household_raw__c01_4",
    "c04":            "household_raw__c04",
    "c07":            "household_raw__c07",
    "c08":            "household_raw__c08",
    "c10":            "household_raw__c10",
    "c11":            "household_raw__c11",
    "c12":            "household_raw__c12",
    "e03":            "household_raw__e03",

    # perceptions & barriers
    "d17":            "household_raw__d17",
    "d18__1":         "household_raw__d18_1",
    "d19":            "household_raw__d19",
    "d20__1":         "household_raw__d20_1",
}

# Load dictionary to build comprehensive maps
RENAME_MAP = dict(SURVEY_ALIASES)
NEW2RAW = {}
LAYER_MAP = {}
MISS_CLASS_MAP = {}

if DICT_PATH.exists():
    with open(DICT_PATH, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            c_name = row["column_name"]
            orig = row["original_code_or_name"]
            lyr = row.get("source_layer", row.get("source", "household"))
            mc = row.get("miss_class", "raw_not_imputed")
            NEW2RAW[c_name] = orig
            LAYER_MAP[c_name] = lyr
            LAYER_MAP[orig] = lyr
            MISS_CLASS_MAP[c_name] = mc
            if orig not in RENAME_MAP:
                RENAME_MAP[orig] = c_name


def resolve(df, raw):
    """Return the column of df that holds survey code or concept `raw`, or None."""
    if df is None:
        return None
    if raw in df.columns:
        return raw
    if raw in SURVEY_ALIASES and SURVEY_ALIASES[raw] in df.columns:
        return SURVEY_ALIASES[raw]
    if raw in RENAME_MAP and RENAME_MAP[raw] in df.columns:
        return RENAME_MAP[raw]
    norm = re.sub(r"[^A-Za-z0-9]+", "_", str(raw)).strip("_").lower()
    for pfx in [
        "household_raw__",
        "dwelling_aggregate__",
        "land_parcel_aggregate__",
        "county_context__",
        "individual_aggregate__",
        "derived_or_unclassified__",
    ]:
        cand = f"{pfx}{norm}"
        if cand in df.columns:
            return cand
    return None


def layer_of(col_or_raw):
    """Returns join layer description for a given column name or original code."""
    col = str(col_or_raw)
    if col in (KEY_RAW, KEY_NEW):
        return "spine key"
    if col in LAYER_MAP:
        lyr = LAYER_MAP[col]
        if lyr == "household":
            return "Household_Information_Data (base spine)"
        if lyr == "dwelling_agg":
            return "Tier1: Dwelling_Units_Data aggregate"
        if lyr == "land_parcel_agg":
            return "Tier1: Land_Parcels_Data aggregate"
        if lyr == "individual_agg":
            return "Tier1: Individual_Data aggregate"
        if lyr == "county_level":
            return "Tier2: county-level institutional aggregate (joined on a01/county)"
    if any(col.startswith(pfx) for pfx in ("county_gov_", "nema_", "wsvc_", "mort_", "loan_", "fin_", "realest_", "inst_", "cty_proj_", "county_context__")):
        return "Tier2: county-level institutional aggregate (joined on a01/county)"
    if col.startswith("dwelling_") or col.startswith("first_dwelling_") or col.startswith("dw_"):
        return "Tier1: Dwelling_Units_Data aggregate"
    if col.startswith("land_") or col.startswith("num_land_") or col.startswith("lp_"):
        return "Tier1: Land_Parcels_Data aggregate"
    if col.startswith("num_") or col.startswith("hh_roster_"):
        return "Tier1: Individual_Data aggregate"
    return "Household_Information_Data (base spine)"


DW_SOURCE = {
    "first_listed_dwelling_type_code": "d03",
    "first_listed_dwelling_attachment_code": "d04",
    "dwelling_has_electricity": "d05",
    "dwelling_has_piped_water": "d06",
    "dwelling_has_air_conditioning": "d07",
    "dwelling_rooms_d08": "d08",
    "dwelling_rooms_d08_1": "d08_1",
    "dwelling_rooms_d09": "d09",
    "dwelling_rooms_d10": "d10",
    "dwelling_floor_material_code": "d14",
    "dwelling_wall_material_code": "d15",
    "dwelling_roof_material_code": "d16",
    "dwelling_area_raw_value": "d11_1",
    "dwelling_area_unit_code": "d11",
    "first_dwelling_area_m2_assumed_units": "dw_area_m2",
    "household_tenure_priority_code": "d12",
}

LP_SOURCE = {
    "land_acquisition_code_first": "i01_3",
    "land_category_code_first": "i04",
    "land_tenure_system_code_first": "i05",
    "land_document_type_code_first": "i06",
    "land_any_no_sell_right": "i08",
    "land_any_no_bequeath_right": "i10",
    "land_max_loss_likelihood_1to5": "i12",
    "land_any_loss_risk": "i12 (>=2)",
    "owns_land": "i00",
}

# ---------------------------------------------------------------------------
# SEMANTIC AUDIT
# (raw_code, layer, sum_meaning, evidence, verdict, note)
# ---------------------------------------------------------------------------
SEMANTIC_AUDIT = [
    # -- identifiers / design --
    ("a01", "hh", "County code (47 levels)", "Verified on data (all 47 present)", "CONSISTENT",
     "Household-level county identifier matching 47 counties."),
    ("a07_1", "hh", "Residence stratum (1=Rural, 2=Urban candidate)", "Consistent with remote vs metro distribution", "INTERNALLY_SUPPORTED",
     "Code 2 is 100% in Nairobi/Mombasa metro; code 1 dominates remote pastoral counties. Value labels still need DDI."),
    ("hhweight", "hh", "Survey design weight", "Sums to ~13.89M (national households)", "CONSISTENT",
     "Renamed survey_weight. Positivity verified, sum matches KNBS housing report magnitude."),
    
    # -- Affordability: Section K and C --
    ("k05", "hh", "Tenant monthly rent (KSh), continuous", "Clean continuous rent, median 3,000 KSh", "CONSISTENT",
     "Corrected extraction names this tenant_monthly_rent_ksh; disproves old extraction label of 'deposit'."),
    ("k02", "hh", "Tenancy written agreement candidate (binary 1/2)", "Binary values among tenants {1: 1,562, 2: 5,383}", "INTERNALLY_SUPPORTED",
     "Corrected extraction keeps household_raw__k02. Disproves old label of continuous rent."),
    ("c14_1", "hh", "Total monthly household expenditure (KSh)", "100% complete, median 10,000 KSh", "INTERNALLY_SUPPORTED",
     "Corrected extraction keeps household_raw__c14_1. Disproves old label of water bill."),
    ("k21", "hh", "Categorical code in tenant module (1, 2, 3)", "Integer codes, not a continuous ratio", "QUARANTINED",
     "Old label of rent_to_income_ratio disproved. Quarantined from primary ratio calculations."),
    ("g02", "hh", "Binary item in infrastructure section G", "4,673 ones vs 6,945 actual renters", "QUARANTINED",
     "Old label of pays_rent disproved. Quarantined; use d12==2 for renter identification."),
    ("g03", "hh", "Road type / surface (4 categorical levels)", "Categorical distribution", "QUARANTINED",
     "Old label of total_monthly_income_ksh disproved. No verified continuous income variable exists."),
    ("g01a", "hh", "Facility distances (metres or minutes; block g01a-g01k)", "11 complete positive columns; owners report 84% >0 for g01h", "UNRESOLVED",
     "Old labels of expenditure categories disproved. Kept as household_raw__g01a-g01k; unresolved until facility mapping and units confirmed."),

    # -- Dwelling & Structure: Section D and Dwelling_Units_Data --
    ("d01", "hh", "Number of dwelling units reported", "Matches dw_agg units enumerated for 100% of households", "CONSISTENT",
     "Dwelling unit count reported by household."),
    ("d03", "dw", "Dwelling type code (first listed unit)", "Categorical codebook", "INTERNALLY_SUPPORTED",
     "Carried as first_listed_dwelling_type_code. Exact response labels need DDI."),
    ("d04", "dw", "Dwelling attachment code (first listed unit)", "Binary / categorical code", "INTERNALLY_SUPPORTED",
     "Carried as first_listed_dwelling_attachment_code. Needs value labels."),
    ("d05", "dw", "Electricity in unit (0/1)", "53% / 47% distribution", "INTERNALLY_SUPPORTED",
     "Carried as dwelling_has_electricity. Old label of 'approved building' disproved."),
    ("d06", "dw", "Piped water in unit (0/1)", "11% yes", "INTERNALLY_SUPPORTED",
     "Carried as dwelling_has_piped_water. Old label of 'planning approval' disproved."),
    ("d07", "dw", "Air conditioning in unit (0/1)", "1% yes", "INTERNALLY_SUPPORTED",
     "Carried as dwelling_has_air_conditioning. Old label of 'hazard zone' disproved."),
    ("d08", "dw", "Room count candidate (d08 >= d09 >= d10)", "Numeric count, median 2, range 1-23", "INTERNALLY_SUPPORTED",
     "Carried as dwelling_rooms_d08. Disproves old label of wall material."),
    ("d08_1", "dw", "Room count sub-item (asked when d08 >= 2)", "Numeric count, range 0-15", "INTERNALLY_SUPPORTED",
     "Carried as dwelling_rooms_d08_1. Structural skip pattern confirmed."),
    ("d09", "dw", "Room count candidate (e.g. habitable rooms)", "Numeric count, range 1-22", "INTERNALLY_SUPPORTED",
     "Carried as dwelling_rooms_d09. Disproves old label of roof material."),
    ("d10", "dw", "Room count candidate (e.g. bedrooms)", "Numeric count, range 1-22", "INTERNALLY_SUPPORTED",
     "Carried as dwelling_rooms_d10. Disproves old label of floor material."),
    ("d11", "dw", "Floor area unit flag (1=sq m, 2=sq ft)", "2 discrete codes with ~6.3x raw median shift", "INTERNALLY_SUPPORTED",
     "Carried as dwelling_area_unit_code. Converted to m2 in extraction with assumed factor."),
    ("d11_1", "dw", "Floor area raw measurement", "Numeric continuous", "INTERNALLY_SUPPORTED",
     "Carried as dwelling_area_raw_value."),
    ("d12", "dw", "Household dwelling tenure type (1=owner, 2=renter)", "Tenant module reproduces renters; owner module reproduces owners", "CONSISTENT",
     "Carried as household_tenure_priority_code. Codes 1 and 2 verified; codes 3 and 4 need labels."),
    ("d14", "dw", "Main floor material (10 levels)", "10 levels, code 1 (earth) 30.5%, code 8 (cement) 44.1%", "CONSISTENT",
     "Carried as dwelling_floor_material_code. Disproves old label of toilet type; needs official labels."),
    ("d15", "dw", "Main wall material (18 levels)", "18 levels", "CONSISTENT",
     "Carried as dwelling_wall_material_code. Disproves old label of cooking fuel; needs official labels."),
    ("d16", "dw", "Main roof material (9 levels)", "9 levels, iron sheets dominate (>85%)", "CONSISTENT",
     "Carried as dwelling_roof_material_code. Disproves old label of lighting source; needs official labels."),

    # -- Land: Section I and Land_Parcels_Data --
    ("i00", "hh", "Household owns land flag (gate for parcels)", "Binary, exactly 9,707 households with parcels", "CONSISTENT",
     "Carried as owns_land. Structural missingness gate for land parcel module."),
    ("i01_3", "lp", "Land acquisition mode (first parcel)", "11 levels, skeleton parcels excluded", "INTERNALLY_SUPPORTED",
     "Carried as land_acquisition_code_first."),
    ("i05", "lp", "Land tenure system (first parcel)", "5 levels, code 98 cleaned", "INTERNALLY_SUPPORTED",
     "Carried as land_tenure_system_code_first. Old misleading lp_has_title removed."),
    ("i06", "lp", "Land document type (first parcel)", "14 levels", "INTERNALLY_SUPPORTED",
     "Carried as land_document_type_code_first. Old misleading lp_primary_use removed."),
    ("i08", "lp", "Right to sell land parcel", "Binary flag among landowners, 98 recoded to NaN", "INTERNALLY_SUPPORTED",
     "Carried as land_any_no_sell_right. Old misleading lp_any_dispute removed."),
    ("i10", "lp", "Right to bequeath land parcel", "Binary flag among landowners, 98 recoded to NaN", "INTERNALLY_SUPPORTED",
     "Carried as land_any_no_bequeath_right. Old misleading lp_any_registered removed."),
    ("i12", "lp", "Perceived likelihood of involuntary loss (1-5)", "Ordinal 1-5 scale among landowners", "INTERNALLY_SUPPORTED",
     "Carried as land_max_loss_likelihood_1to5 and land_any_loss_risk. Old lp_any_collateral removed."),

    # -- Services: Section C and E --
    ("c01_1", "hh", "Main drinking water source (12 levels)", "12 categorical levels", "NEEDS_VALUE_LABELS",
     "Carried as household_raw__c01_1. Labels needed before categorization."),
    ("c01_4", "hh", "Water travel time (minutes)", "Numeric count, MNAR flag present", "NEEDS_UNIT_CONFIRMATION",
     "Carried as household_raw__c01_4. Zero vs missing for piped supply needs confirmation."),
    ("c04", "hh", "Toilet / sanitation facility type (14 levels)", "14 categorical levels", "NEEDS_VALUE_LABELS",
     "Carried as household_raw__c04. Disproves old label of liquid waste disposal."),
    ("c07", "hh", "Handwashing facility (5 levels)", "5 categorical levels", "NEEDS_VALUE_LABELS",
     "Carried as household_raw__c07. Disproves old label of electricity connection."),
    ("c08", "hh", "Electricity connection in household (binary)", "Binary 0/1", "NEEDS_VALUE_LABELS",
     "Carried as household_raw__c08. Disproves old label of adequacy rating."),
    ("c10", "hh", "Lighting energy source (13 levels)", "13 categorical levels", "NEEDS_VALUE_LABELS",
     "Carried as household_raw__c10. Disproves old label of internet access type."),
    ("c11", "hh", "Cooking energy source (15 levels)", "15 categorical levels", "NEEDS_VALUE_LABELS",
     "Carried as household_raw__c11. Disproves old label of road access type."),
    ("c12", "hh", "Cookstove type (11 levels)", "11 categorical levels", "NEEDS_VALUE_LABELS",
     "Carried as household_raw__c12. Disproves old label of health facility type."),
    ("e03", "hh", "Solid waste disposal method (11 levels)", "11 categorical levels", "NEEDS_VALUE_LABELS",
     "Carried as household_raw__e03. Disproves old label of years at current address."),

    # -- Demographic / Roster --
    ("hh_size", "ind", "Household roster count", "Matches Individual_Data roster rows for 100% of households", "CONSISTENT",
     "Carried as hh_roster_count. Verified household size."),
    ("any_disability", "ind", "Household member with disability", "Derived from Washington Group questions", "CONSISTENT",
     "Carried as any_member_with_disability. Verified inclusion modifier."),
    ("female_headed", "ind", "Female-headed household flag", "Derived from head relationship and sex", "CONSISTENT",
     "Carried as is_female_headed_hh. Verified equity descriptor."),
]

# ---------------------------------------------------------------------------
# COUNTY CONTEXT FLAGS
# Tier-2 county-level aggregates quarantined from household hardship profile
# ---------------------------------------------------------------------------
COUNTY_CONTEXT_FLAGS = [
    ("county_gov_*", "cty_housing_stock, cty_housing_backlog, cty_planning_staff, cty_permits_issued",
     "County government housing/planning office indicators; ~47 distinct values. Context only."),
    ("nema_*", "nema_eia_applications, nema_eia_approvals, nema_approval_rate",
     "Environmental impact assessment indicators at county level. Context only."),
    ("wsvc_*", "wsvc_water_connections, wsvc_volume_produced_m3, wsvc_system_efficiency",
     "Water service provider utility-level metrics aggregated to county. Context only."),
    ("mort_*", "mort_n_institutions, mort_interest_rate, mort_ltv_ratio, mort_avg_term_years",
     "Mortgage market indicators by county; only ~15 counties have active providers. Context only."),
    ("loan_*", "loan_n_accounts, loan_avg_size, loan_outstanding, loan_total_book",
     "Commercial bank housing loan volumes by county. Context only."),
    ("fin_*", "fin_portfolio, fin_loans_disbursed, fin_npl_ratio",
     "Housing financier institutional portfolio aggregates. Context only."),
    ("realest_*", "realest_n_establishments, realest_avg_ra8, realest_avg_ra13",
     "Real estate developer survey responses aggregated to county. Context only."),
    ("inst_*", "inst_n_establishments, inst_n_developers, inst_e5_4a_mean",
     "Institutional office responses aggregated to county. Context only."),
    ("cty_proj_*", "cty_proj_n_projects, cty_proj_planned_units, cty_proj_avg_sale_price",
     "Project-level development data aggregated to county. Context only."),
]

# ---------------------------------------------------------------------------
# OLD EXTRACTION CLAIMS
# Mapping of raw survey codes to their old misleading or incorrect friendly names
# in earlier extractions, used for explicit audit comparison in Part B.
# ---------------------------------------------------------------------------
OLD_EXTRACTION_CLAIMS = {
    "a01": "county_code",
    "a07_1": "residence_stratum_code",
    "hhweight": "survey_weight",
    "k05": "tenant_deposit_amount",
    "k02": "tenant_monthly_rent_continuous",
    "c14_1": "monthly_water_expenditure_ksh",
    "k21": "rent_to_income_ratio",
    "g02": "pays_rent",
    "g03": "total_monthly_income_ksh",
    "g01a": "expenditure_food_or_groceries",
    "g01h": "monthly_rent_expenditure_ksh",
    "g01a-k": "various_household_expenditure_items",
    "d01": "dwelling_units_reported",
    "d03": "dwelling_type_code",
    "d04": "dwelling_attachment_code",
    "d05": "approved_building_flag",
    "d06": "planning_approval_flag",
    "d07": "hazard_zone_flag",
    "d08": "dwelling_wall_material_code",
    "d08_1": "dwelling_wall_material_other",
    "d09": "dwelling_roof_material_code",
    "d10": "dwelling_floor_material_code",
    "d11": "dwelling_area_unit_code",
    "d11_1": "dwelling_area_raw_value",
    "d12": "dwelling_tenure_type",
    "d14": "toilet_facility_type",
    "d15": "cooking_energy_source",
    "d16": "lighting_energy_source",
    "i00": "owns_land",
    "i01_3": "land_acquisition_mode",
    "i05": "lp_has_title (misleading title flag)",
    "i06": "lp_primary_use (misleading land use flag)",
    "i08": "lp_any_dispute (misleading dispute flag)",
    "i10": "lp_any_registered (misleading registration flag)",
    "i12": "lp_any_collateral (misleading collateral flag)",
    "c01_1": "drinking_water_source",
    "c01_4": "water_collection_time_minutes",
    "c04": "liquid_waste_disposal_method",
    "c07": "electricity_connection_flag",
    "c08": "dwelling_adequacy_rating",
    "c10": "internet_access_type",
    "c11": "road_access_type",
    "c12": "health_facility_type",
    "e03": "years_at_current_address",
    "hh_size": "hh_roster_count",
    "any_disability": "any_member_with_disability",
    "female_headed": "is_female_headed_hh",
}
