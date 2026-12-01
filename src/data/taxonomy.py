"""Domain taxonomy, SLA standards, and aggregated Madhya Pradesh geography."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple


ROOT_CAUSE_TAXONOMY: Dict[str, str] = {
    "infrastructure_fault": "Physical asset failure (broken handpump, damaged transformer, collapsed drain, road damage).",
    "closure_without_resolution": "Ticket closed on portal without field verification or actual resolution, triggering rapid repeats.",
    "resource_gap": "Shortage of field staff, equipment, or stock (lineman vacancy, doctor absence, ration stockout).",
    "process_failure": "Systemic workflow, portal, eKYC, or billing/certification bottleneck causing repeated rejections.",
    "coordination_gap": "Inter-departmental handoff breakdown (e.g., pipeline dug road not restored between PHED and PWD).",
}


@dataclass(frozen=True)
class SubCategorySpec:
    """Service-delivery sub-category and its CM Helpline 181 SLA target."""

    department: str
    category: str
    sub_category: str
    sla_days: int


SUBCATEGORY_SPECS: Tuple[SubCategorySpec, ...] = (
    SubCategorySpec("PHED", "Drinking Water Supply", "Handpump Repair", 7),
    SubCategorySpec("PHED", "Drinking Water Supply", "Pipeline Leakage", 5),
    SubCategorySpec("PHED", "Drinking Water Supply", "Contaminated Water", 3),
    SubCategorySpec("PHED", "Rural Water Scheme", "Nal Jal Scheme Delay", 14),
    SubCategorySpec("PHED", "Rural Water Scheme", "Low Water Pressure", 7),
    SubCategorySpec("Energy (DISCOM)", "Power Outage", "Transformer Failure", 3),
    SubCategorySpec("Energy (DISCOM)", "Power Outage", "Frequent Voltage Fluctuation", 5),
    SubCategorySpec("Energy (DISCOM)", "Billing & Metering", "Inflated Electricity Bill", 10),
    SubCategorySpec("Energy (DISCOM)", "Billing & Metering", "Faulty Meter Replacement", 14),
    SubCategorySpec("Urban Development", "Sanitation & Drainage", "Blocked Drain / Nali", 4),
    SubCategorySpec("Urban Development", "Sanitation & Drainage", "Garbage Collection Irregularity", 3),
    SubCategorySpec("Urban Development", "Street Lighting", "Non-Functional Streetlight", 5),
    SubCategorySpec("Food & Civil Supplies", "PDS & Ration", "Ration Card eKYC Error", 10),
    SubCategorySpec("Food & Civil Supplies", "PDS & Ration", "FPS Stock Shortage", 5),
    SubCategorySpec("Revenue", "Land & Certificates", "Mutation / Namantaran Delay", 21),
    SubCategorySpec("Revenue", "Land & Certificates", "Income / Caste Certificate Delay", 15),
    SubCategorySpec("PWD", "Roads & Bridges", "Potholes / Damaged Road", 14),
    SubCategorySpec("PWD", "Roads & Bridges", "Road Cut After Pipeline Work", 10),
    SubCategorySpec("Health", "Primary Healthcare", "Doctor / ANM Absence", 3),
    SubCategorySpec("Health", "Primary Healthcare", "Medicine Stockout at PHC", 5),
)

SLA_BY_SUBCATEGORY: Dict[str, int] = {s.sub_category: s.sla_days for s in SUBCATEGORY_SPECS}
SLA_BY_DEPARTMENT: Dict[str, int] = {
    "PHED": 7,
    "Energy (DISCOM)": 5,
    "Urban Development": 4,
    "Food & Civil Supplies": 7,
    "Revenue": 18,
    "PWD": 12,
    "Health": 4,
}


@dataclass(frozen=True)
class BlockCentroid:
    """Aggregated block/ward centroid (no individual-level coordinates)."""

    district: str
    block_ward: str
    lat: float
    lon: float


# 18 MP districts with 4 aggregated blocks/wards each (72 total aggregated locations)
MP_LOCATIONS: Tuple[BlockCentroid, ...] = (
    BlockCentroid("Bhopal", "Berasia Block", 23.6345, 77.4321),
    BlockCentroid("Bhopal", "Phanda Block", 23.2156, 77.3025),
    BlockCentroid("Bhopal", "Kolar Ward-80", 23.1686, 77.4199),
    BlockCentroid("Bhopal", "Govindpura Ward-62", 23.2498, 77.4545),
    BlockCentroid("Indore", "Depalpur Block", 22.8520, 75.5451),
    BlockCentroid("Indore", "Mhow Block", 22.5524, 75.7565),
    BlockCentroid("Indore", "Sanwer Block", 22.9718, 75.8266),
    BlockCentroid("Indore", "Vijay Nagar Ward-36", 22.7533, 75.8937),
    BlockCentroid("Jabalpur", "Adhartal Ward-44", 23.2041, 79.9510),
    BlockCentroid("Jabalpur", "Patan Block", 23.2848, 79.6873),
    BlockCentroid("Jabalpur", "Sihora Block", 23.4857, 80.1072),
    BlockCentroid("Jabalpur", "Kundam Block", 23.2189, 80.3514),
    BlockCentroid("Gwalior", "Morar Ward-22", 26.2236, 78.2219),
    BlockCentroid("Gwalior", "Dabra Block", 25.8950, 78.3340),
    BlockCentroid("Gwalior", "Bhitarwar Block", 25.7997, 78.1173),
    BlockCentroid("Gwalior", "Lashkar Ward-41", 26.2015, 78.1578),
    BlockCentroid("Ujjain", "Tarana Block", 23.3324, 76.0389),
    BlockCentroid("Ujjain", "Barnagar Block", 23.0589, 75.3821),
    BlockCentroid("Ujjain", "Mahidpur Block", 23.4879, 75.6565),
    BlockCentroid("Ujjain", "Freeganj Ward-18", 23.1765, 75.7885),
    BlockCentroid("Sagar", "Khurai Block", 24.0419, 78.3274),
    BlockCentroid("Sagar", "Bina Block", 24.1812, 78.1983),
    BlockCentroid("Sagar", "Rehli Block", 23.6352, 79.0548),
    BlockCentroid("Sagar", "Makronia Ward-12", 23.8548, 78.7955),
    BlockCentroid("Rewa", "Sirmaur Block", 24.8473, 81.3832),
    BlockCentroid("Rewa", "Mauganj Block", 24.6778, 81.8742),
    BlockCentroid("Rewa", "Hanumana Block", 24.7695, 82.0942),
    BlockCentroid("Rewa", "Civil Lines Ward-15", 24.5362, 81.3037),
    BlockCentroid("Satna", "Maihar Block", 24.2651, 80.7582),
    BlockCentroid("Satna", "Nagod Block", 24.5673, 80.5882),
    BlockCentroid("Satna", "Amarpatan Block", 24.3168, 80.9854),
    BlockCentroid("Satna", "Kolgawan Ward-27", 24.5772, 80.8322),
    BlockCentroid("Ratlam", "Jaora Block", 23.6355, 75.1258),
    BlockCentroid("Ratlam", "Alot Block", 23.7582, 75.5529),
    BlockCentroid("Ratlam", "Sailana Block", 23.4658, 74.9182),
    BlockCentroid("Ratlam", "Station Road Ward-19", 23.3315, 75.0367),
    BlockCentroid("Dewas", "Sonkatch Block", 22.9710, 76.3489),
    BlockCentroid("Dewas", "Bagli Block", 22.6481, 76.3516),
    BlockCentroid("Dewas", "Kannod Block", 22.6682, 76.7376),
    BlockCentroid("Dewas", "AB Road Ward-14", 22.9676, 76.0534),
    BlockCentroid("Chhindwara", "Parasia Block", 22.1995, 78.7652),
    BlockCentroid("Chhindwara", "Pandhurna Block", 21.5944, 78.5228),
    BlockCentroid("Chhindwara", "Amarwara Block", 22.3021, 79.1605),
    BlockCentroid("Chhindwara", "Chandan Ward-09", 22.0574, 78.9382),
    BlockCentroid("Morena", "Ambah Block", 26.7068, 78.2279),
    BlockCentroid("Morena", "Joura Block", 26.3504, 77.7867),
    BlockCentroid("Morena", "Sabalgarh Block", 26.2504, 77.4052),
    BlockCentroid("Morena", "Jiwaji Ward-11", 26.4989, 77.9940),
    BlockCentroid("Sehore", "Ashta Block", 23.0185, 76.7212),
    BlockCentroid("Sehore", "Ichhawar Block", 23.0209, 77.0181),
    BlockCentroid("Sehore", "Nasrullaganj Block", 22.7124, 77.2439),
    BlockCentroid("Sehore", "Mandi Ward-08", 23.2032, 77.0844),
    BlockCentroid("Vidisha", "Basoda Block", 23.8511, 77.9347),
    BlockCentroid("Vidisha", "Sironj Block", 24.1014, 77.6901),
    BlockCentroid("Vidisha", "Kurwai Block", 24.1156, 78.0378),
    BlockCentroid("Vidisha", "Civil Ward-05", 23.5251, 77.8081),
    BlockCentroid("Betul", "Multai Block", 21.7716, 78.2571),
    BlockCentroid("Betul", "Amla Block", 21.9228, 78.1261),
    BlockCentroid("Betul", "Bhainsdehi Block", 21.6462, 77.6248),
    BlockCentroid("Betul", "Ganj Ward-16", 21.9016, 77.8961),
    BlockCentroid("Shahdol", "Burhar Block", 23.2191, 81.5318),
    BlockCentroid("Shahdol", "Beohari Block", 24.0273, 81.3782),
    BlockCentroid("Shahdol", "Jaisinghnagar Block", 23.6224, 81.3911),
    BlockCentroid("Shahdol", "Sohagpur Ward-10", 23.3005, 81.3621),
    BlockCentroid("Damoh", "Hatta Block", 24.1181, 79.5897),
    BlockCentroid("Damoh", "Patharia Block", 23.9035, 79.1932),
    BlockCentroid("Damoh", "Tendukheda Block", 23.3941, 79.5469),
    BlockCentroid("Damoh", "Civil Ward-07", 23.8323, 79.4387),
    BlockCentroid("Khandwa", "Pandhana Block", 21.7016, 76.2248),
    BlockCentroid("Khandwa", "Harsud Block", 22.0942, 76.7376),
    BlockCentroid("Khandwa", "Punasa Block", 22.2286, 76.3958),
    BlockCentroid("Khandwa", "Rameshwar Ward-21", 21.8314, 76.3498),
)

LOCATION_LOOKUP: Dict[Tuple[str, str], BlockCentroid] = {
    (loc.district, loc.block_ward): loc for loc in MP_LOCATIONS
}
DISTRICTS: List[str] = sorted({loc.district for loc in MP_LOCATIONS})


@dataclass(frozen=True)
class PlantedPatternSpec:
    """Synthetic planted root-cause pattern for controlled evaluation."""

    pattern_id: str
    root_cause_type: str
    department: str
    category: str
    sub_category: str
    district: str
    block_ward: str
    start_day: int
    end_day: int
    target_count: int
    description: str


PLANTED_PATTERNS: Tuple[PlantedPatternSpec, ...] = (
    PlantedPatternSpec(
        pattern_id="PAT_HANDPUMP_BHOPAL",
        root_cause_type="infrastructure_fault",
        department="PHED",
        category="Drinking Water Supply",
        sub_category="Handpump Repair",
        district="Bhopal",
        block_ward="Berasia Block",
        start_day=50,
        end_day=120,
        target_count=340,
        description="Broken handpump cylinder & rising pipe in Berasia Block causing repeat complaints.",
    ),
    PlantedPatternSpec(
        pattern_id="PAT_FAKE_CLOSURE_INDORE",
        root_cause_type="closure_without_resolution",
        department="Energy (DISCOM)",
        category="Power Outage",
        sub_category="Transformer Failure",
        district="Indore",
        block_ward="Depalpur Block",
        start_day=70,
        end_day=145,
        target_count=360,
        description="Transformer faults closed on phone without field verification, triggering repeats within 5 days.",
    ),
    PlantedPatternSpec(
        pattern_id="PAT_STAFF_GAP_REWA",
        root_cause_type="resource_gap",
        department="Energy (DISCOM)",
        category="Power Outage",
        sub_category="Frequent Voltage Fluctuation",
        district="Rewa",
        block_ward="Mauganj Block",
        start_day=80,
        end_day=160,
        target_count=310,
        description="Lineman staffing gap in Mauganj Block causing SLA breaches and unaddressed outages.",
    ),
    PlantedPatternSpec(
        pattern_id="PAT_EKYC_SAGAR",
        root_cause_type="process_failure",
        department="Food & Civil Supplies",
        category="PDS & Ration",
        sub_category="Ration Card eKYC Error",
        district="Sagar",
        block_ward="Khurai Block",
        start_day=90,
        end_day=165,
        target_count=320,
        description="Ration eKYC portal biometric sync error rejecting eligible beneficiaries repeatedly.",
    ),
    PlantedPatternSpec(
        pattern_id="PAT_COORD_JABALPUR",
        root_cause_type="coordination_gap",
        department="PWD",
        category="Roads & Bridges",
        sub_category="Road Cut After Pipeline Work",
        district="Jabalpur",
        block_ward="Adhartal Ward-44",
        start_day=100,
        end_day=170,
        target_count=300,
        description="Pipeline excavation left open between PHED and PWD in Adhartal Ward-44.",
    ),
    PlantedPatternSpec(
        pattern_id="PAT_DRAIN_GWALIOR",
        root_cause_type="infrastructure_fault",
        department="Urban Development",
        category="Sanitation & Drainage",
        sub_category="Blocked Drain / Nali",
        district="Gwalior",
        block_ward="Morar Ward-22",
        start_day=120,
        end_day=175,
        target_count=330,
        description="Collapsed culvert drain causing sewage overflow in Morar Ward-22.",
    ),
)
