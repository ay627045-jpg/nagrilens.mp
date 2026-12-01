"""Synthetic multilingual grievance generator for CM Helpline 181 (Madhya Pradesh).

Generates ~20,000 Hindi (Devanagari), English, and Hinglish grievances with
realistic PII (immediately redacted prior to storage) and 6 planted root-cause
patterns for reproducible evaluation.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from src.data.taxonomy import (
    MP_LOCATIONS,
    PLANTED_PATTERNS,
    SLA_BY_SUBCATEGORY,
    SUBCATEGORY_SPECS,
    PlantedPatternSpec,
    SubCategorySpec,
)
from src.db.models import Grievance
from src.privacy.redactor import redact_text


BASE_START_DATE = datetime(2026, 6, 4, 8, 0, tzinfo=timezone.utc)
TOTAL_DAYS = 180

# Multilingual template bank per sub_category: (en, hi, hinglish)
_SUBCATEGORY_TEMPLATES: Dict[str, Dict[str, List[str]]] = {
    "Handpump Repair": {
        "en": [
            "Public handpump is broken for {days} days, no drinking water available in our area.",
            "Handpump handle and cylinder damaged, villagers facing acute water crisis.",
            "Repeatedly reported faulty handpump near school ground, still not repaired.",
        ],
        "hi": [
            "हमारे क्षेत्र का सरकारी हैंडपंप {days} दिनों से खराब पड़ा है, पीने के पानी की भारी समस्या है।",
            "हैंडपंप का सिलेंडर और पाइप टूटा हुआ है, पानी नहीं निकल रहा है।",
            "बार-बार शिकायत करने के बाद भी हैंडपंप की मरम्मत नहीं की गई।",
        ],
        "hinglish": [
            "Hamare area ka handpump {days} din se kharab hai, peene ka paani bilkul nahi aa raha.",
            "Handpump ka cylinder toot gaya hai, subah se log pareshan hain.",
            "Kai baar 181 par shikayat ki par handpump repair nahi hua.",
        ],
    },
    "Pipeline Leakage": {
        "en": [
            "Main drinking water pipeline is leaking heavily and wasting clean water on the street.",
            "Broken water supply pipe causing low pressure and muddy puddles.",
        ],
        "hi": [
            "मुख्य पेयजल पाइपलाइन में भारी रिसाव हो रहा है, सड़क पर पानी बह रहा है।",
            "पाइपलाइन फटने से घरों में पानी नहीं पहुंच रहा और कीचड़ फैल रहा है।",
        ],
        "hinglish": [
            "Paani ki main pipeline toot gayi hai aur roz hazaron liter paani beh raha hai.",
            "Pipeline leakage ki wajah se ghar mein paani ka pressure bahut kam hai.",
        ],
    },
    "Contaminated Water": {
        "en": [
            "Tap water supply smells foul and looks muddy; children are falling sick.",
            "Sewage mixing with drinking water line since last {days} days.",
        ],
        "hi": [
            "नल से गंदा और बदबूदार पानी आ रहा है, लोगों के बीमार होने का खतरा है।",
            "पीने के पानी की लाइन में सीवर का पानी मिल रहा है, तुरंत जांच कराएं।",
        ],
        "hinglish": [
            "Nal se bahut ganda aur badboodar paani aa raha hai, peene layak nahi hai.",
            "Drinking water mein drainage ka paani mix ho raha hai pichhle {days} din se.",
        ],
    },
    "Nal Jal Scheme Delay": {
        "en": [
            "Nal Jal household tap connection work stopped midway for {days} days.",
            "Overhead water tank constructed under Jal Jeevan Mission but supply has not started.",
        ],
        "hi": [
            "नल जल योजना के तहत पाइप बिछाने का काम {days} दिनों से अधूरा पड़ा है।",
            "पानी की टंकी बन चुकी है लेकिन अभी तक नल से जल सप्लाई शुरू नहीं हुई।",
        ],
        "hinglish": [
            "Nal Jal yojana ka kaam {days} din se ruka hua hai, ghar mein tap connection nahi mila.",
            "Gaon mein tanki ban gayi par paani supply abhi tak chalu nahi hui.",
        ],
    },
    "Low Water Pressure": {
        "en": [
            "Morning water supply arrives for only 10 minutes with very weak pressure.",
            "Tail-end houses receive zero water during supply hours.",
        ],
        "hi": [
            "सुबह नल में पानी का दबाव बहुत कम आता है, केवल 10 मिनट पानी मिलता है।",
            "अंतिम छोर के घरों तक पानी बिल्कुल नहीं पहुंच रहा है।",
        ],
        "hinglish": [
            "Subah paani ka pressure itna kam hai ki motor bhi nahi utha rahi.",
            "Last line ke gharon mein bilkul paani nahi pahunch raha hai.",
        ],
    },
    "Transformer Failure": {
        "en": [
            "Distribution transformer burnt out {days} days ago; entire locality is in complete blackout.",
            "100 KVA transformer tripping and sparking continuously, no replacement sent.",
        ],
        "hi": [
            "क्षेत्र का ट्रांसफार्मर {days} दिनों से जला पड़ा है, पूरे इलाके में बिजली बंद है।",
            "ट्रांसफार्मर से चिंगारी निकलने के बाद बिजली पूरी तरह गुल है।",
        ],
        "hinglish": [
            "Area ka transformer {days} din se jala hua hai, poori basti mein light nahi hai.",
            "Transformer kharab hone se garmi aur padhai mein bahut dikkat ho rahi hai.",
        ],
    },
    "Frequent Voltage Fluctuation": {
        "en": [
            "Severe voltage fluctuation and unscheduled power cuts damaging home appliances.",
            "Low voltage makes tube lights and water pumps unusable every evening.",
        ],
        "hi": [
            "अत्यधिक वोल्टेज उतार-चढ़ाव और अघोषित बिजली कटौती से उपकरण खराब हो रहे हैं।",
            "शाम को बहुत कम वोल्टेज आने से मोटर और पंखे नहीं चल पाते।",
        ],
        "hinglish": [
            "Roz raat ko voltage bahut kam ho jata hai aur baar-baar light cut hoti hai.",
            "High low voltage ki wajah se fridge aur motor jal rahe hain.",
        ],
    },
    "Inflated Electricity Bill": {
        "en": [
            "Received inflated electricity bill of Rs 18500 without actual meter reading.",
            "Average billing applied for three months despite working meter.",
        ],
        "hi": [
            "मीटर रीडिंग लिए बिना 18500 रुपये का अत्यधिक बिजली बिल भेज दिया गया है।",
            "मीटर सही होने के बावजूद तीन माह से औसत बिल आ रहा है, सुधार करें।",
        ],
        "hinglish": [
            "Bina meter reading ke bahut zyada bijli bill bhej diya gaya hai.",
            "Average bill lagatar aa raha hai jabki meter bilkul theek chal raha hai.",
        ],
    },
    "Faulty Meter Replacement": {
        "en": [
            "Burnt electricity meter not replaced despite paying fee {days} days ago.",
            "Digital meter display is blank and complaint remains pending.",
        ],
        "hi": [
            "जले हुए बिजली मीटर को बदलने के लिए शुल्क जमा करने के {days} दिन बाद भी नया मीटर नहीं लगा।",
            "मीटर की स्क्रीन बंद है और विभाग द्वारा बदला नहीं जा रहा।",
        ],
        "hinglish": [
            "Meter kharab hue {days} din ho gaye, fees jama karne ke baad bhi replacement nahi hua.",
            "Electric meter display band hai, naya meter lagane ki kripa karein.",
        ],
    },
    "Blocked Drain / Nali": {
        "en": [
            "Main storm drain is choked with silt and sewage is overflowing onto the road.",
            "Open nali has not been cleaned for weeks, causing foul smell and mosquitoes.",
        ],
        "hi": [
            "मुख्य नाली कचरे और गाद से जाम है, गंदा पानी सड़क पर बह रहा है।",
            "हफ्तों से नाली की सफाई नहीं हुई है, मच्छर और बदबू से लोग परेशान हैं।",
        ],
        "hinglish": [
            "Main nali poori tarah block hai, ganda paani road par bhar raha hai.",
            "Nali saaf na hone se machhar aur bimari badh rahi hai.",
        ],
    },
    "Garbage Collection Irregularity": {
        "en": [
            "Door-to-door garbage collection tipper has not visited our lane for {days} days.",
            "Waste pile accumulating at corner due to irregular municipal sanitation.",
        ],
        "hi": [
            "कचरा गाड़ी {days} दिनों से हमारे इलाके में कचरा उठाने नहीं आई है।",
            "सफाई कर्मचारी नियमित नहीं आने से गली में कचरे का ढेर लग गया है।",
        ],
        "hinglish": [
            "Kachra gaadi pichhle {days} din se nahi aa rahi, jagah-jagah gandagi faili hai.",
            "Safai karamchari regular nahi aate, kachra uthwaya jaye.",
        ],
    },
    "Non-Functional Streetlight": {
        "en": [
            "LED streetlights on main road are off for {days} days creating safety risk at night.",
            "Multiple electric poles have fused streetlights near bus stop.",
        ],
        "hi": [
            "मुख्य मार्ग की स्ट्रीट लाइट {days} दिनों से बंद हैं, रात में अंधेरा रहता है।",
            "बस स्टॉप के पास कई खंभों की एलईडी लाइट खराब पड़ी है।",
        ],
        "hinglish": [
            "Main road ki street light {days} din se band hai, raat mein chalna mushkil hai.",
            "Khambhe par LED light kharab hai, jaldi theek karwayein.",
        ],
    },
    "Ration Card eKYC Error": {
        "en": [
            "PDS eKYC verification failing repeatedly on portal; family denied monthly ration.",
            "Biometric authentication error on PoS machine blocking ration distribution.",
        ],
        "hi": [
            "राशन कार्ड ई-केवाईसी पोर्टल पर बार-बार त्रुटि आ रही है, राशन नहीं मिल पा रहा।",
            "पॉश मशीन में अंगूठा सत्यापन विफल होने से परिवार को अनाज नहीं मिला।",
        ],
        "hinglish": [
            "Ration card eKYC baar-baar fail ho raha hai portal error ki wajah se.",
            "FPS par eKYC sync na hone se is mahine ka ration nahi mila.",
        ],
    },
    "FPS Stock Shortage": {
        "en": [
            "Fair Price Shop ran out of wheat and rice before mid-month; beneficiaries turned away.",
            "Ration dealer opens shop irregularly and cites stock shortage.",
        ],
        "hi": [
            "उचित मूल्य दुकान पर महीने के बीच में ही गेहूं और चावल का स्टॉक खत्म हो गया।",
            "राशन डीलर समय पर दुकान नहीं खोलता और स्टॉक न होने की बात कहता है।",
        ],
        "hinglish": [
            "Control ki dukaan par gehun aur chawal ka stock khatam bata kar wapas bhej dete hain.",
            "Ration dealer time par dukaan nahi kholta, stock shortage bolta hai.",
        ],
    },
    "Mutation / Namantaran Delay": {
        "en": [
            "Agricultural land mutation (Namantaran) application pending with Tehsil for {days} days.",
            "Undisputed land transfer file stuck without hearing date.",
        ],
        "hi": [
            "अविवादित भूमि नामांतरण का प्रकरण तहसील में {days} दिनों से लंबित है।",
            "जमीन की रजिस्ट्री के बाद भी नामांतरण आदेश जारी नहीं किया गया।",
        ],
        "hinglish": [
            "Zameen ka namantaran application {days} din se tehsil mein pending hai.",
            "Registry ke baad bhi mutation order abhi tak pass nahi hua.",
        ],
    },
    "Income / Caste Certificate Delay": {
        "en": [
            "Income and caste certificate application stuck at verification stage beyond SLA.",
            "Student scholarship deadline approaching while certificate remains pending.",
        ],
        "hi": [
            "आय एवं जाति प्रमाण पत्र का आवेदन समय-सीमा बीतने के बाद भी लंबित है।",
            "छात्रवृत्ति की अंतिम तिथि नजदीक है पर प्रमाण पत्र जारी नहीं हुआ।",
        ],
        "hinglish": [
            "Income aur caste certificate ka verification {days} din se atka hua hai.",
            "Scholarship form ke liye certificate chahiye par tehsil se approve nahi ho raha.",
        ],
    },
    "Potholes / Damaged Road": {
        "en": [
            "Main link road is full of deep potholes causing daily two-wheeler accidents.",
            "Asphalt washed away leaving large craters on approach road.",
        ],
        "hi": [
            "मुख्य संपर्क मार्ग पर बड़े-बड़े गड्ढे हो गए हैं जिससे आए दिन दुर्घटनाएं हो रही हैं।",
            "सड़क पूरी तरह उखड़ चुकी है, एंबुलेंस और स्कूल बस निकलना कठिन है।",
        ],
        "hinglish": [
            "Main road par bahut bade gaddhe ho gaye hain, roz accidents ho rahe hain.",
            "Road poori tarah toot gayi hai, baarish mein paani bhar jata hai.",
        ],
    },
    "Road Cut After Pipeline Work": {
        "en": [
            "Road was excavated for water pipeline {days} days ago and left unrestored by departments.",
            "Open trench after pipeline laying blocking traffic; PWD and PHED blame each other.",
        ],
        "hi": [
            "पाइपलाइन डालने के लिए {days} दिन पहले खोदी गई सड़क की मरम्मत नहीं हुई है।",
            "खुदे गड्ढे के कारण आवागमन बाधित है, विभाग एक-दूसरे पर जिम्मेदारी डाल रहे हैं।",
        ],
        "hinglish": [
            "Pipeline ke liye {days} din pehle road khodi gayi thi, abhi tak repair nahi hui.",
            "PHED ne gaddha khoda aur PWD ne road band nahi ki, aam janta pareshan hai.",
        ],
    },
    "Doctor / ANM Absence": {
        "en": [
            "Primary Health Centre remains without doctor or ANM during OPD hours.",
            "Pregnant women and patients returning untreated due to staff absence at PHC.",
        ],
        "hi": [
            "प्राथमिक स्वास्थ्य केंद्र में ओपीडी समय पर डॉक्टर और एएनएम अनुपस्थित रहते हैं।",
            "स्टाफ न होने के कारण मरीजों को बिना इलाज लौटना पड़ रहा है।",
        ],
        "hinglish": [
            "PHC hospital mein doctor aur ANM regular nahi aate, patients pareshan hain.",
            "Health centre par staff ki kami se ilaj nahi mil pa raha hai.",
        ],
    },
    "Medicine Stockout at PHC": {
        "en": [
            "Essential fever, ORS, and antibiotic medicines out of stock at local health centre.",
            "Patients forced to buy basic medicines from private shops.",
        ],
        "hi": [
            "स्वास्थ्य केंद्र में बुखार, ओआरएस और जरूरी दवाइयों का स्टॉक उपलब्ध नहीं है।",
            "मरीजों को बाहर मेडिकल स्टोर से महंगी दवा खरीदनी पड़ रही है।",
        ],
        "hinglish": [
            "Sarkari dawakhane mein bukhar aur basic dawaiyan khatam hain.",
            "PHC par medicine stockout hai, bahar se dawai leni pad rahi hai.",
        ],
    },
}

_PLANTED_TEMPLATES: Dict[str, Dict[str, List[str]]] = {
    "PAT_HANDPUMP_BHOPAL": {
        "en": [
            "Berasia main basti handpump cylinder broken again; third complaint this month without permanent repair.",
            "Handpump near panchayat bhawan in Berasia Block is non-functional for {days} days, pipe casing cracked.",
        ],
        "hi": [
            "बेरसिया ब्लॉक बस्ती का हैंडपंप फिर टूट गया है, सिलेंडर व पाइप खराब होने से पानी बंद है।",
            "बेरसिया में पंचायत भवन के पास हैंडपंप {days} दिनों से बंद पड़ा है, स्थायी मरम्मत नहीं हो रही।",
        ],
        "hinglish": [
            "Berasia main basti ka handpump fir kharab ho gaya, cylinder aur pipe toota hua hai.",
            "Berasia Block mein handpump {days} din se band hai, permanent repair nahi ho rahi.",
        ],
    },
    "PAT_FAKE_CLOSURE_INDORE": {
        "en": [
            "Transformer failure in Depalpur Block marked closed on phone without lineman visit; still no power.",
            "Complaint closed falsely as resolved while village transformer remains burnt for {days} days.",
        ],
        "hi": [
            "देपालपुर ब्लॉक में ट्रांसफार्मर खराब है लेकिन बिना मौके पर आए फोन पर शिकायत बंद कर दी गई।",
            "बिजली अब तक नहीं आई और पोर्टल पर फर्जी निराकरण दर्ज कर दिया गया है।",
        ],
        "hinglish": [
            "Depalpur Block mein transformer abhi bhi jala hai par bina field visit ticket close kar diya.",
            "Phone par jhootha nirakaran dikha kar complaint band kar di, light abhi tak nahi aayi.",
        ],
    },
    "PAT_STAFF_GAP_REWA": {
        "en": [
            "No lineman posted in Mauganj feeder section; voltage fluctuation and line faults pending for {days} days.",
            "DISCOM office cites lineman staffing shortage while power outage continues across Mauganj Block.",
        ],
        "hi": [
            "मऊगंज ब्लॉक में लाइनमैन का पद खाली होने से बिजली फॉल्ट {days} दिनों से ठीक नहीं हो पा रहे।",
            "विभाग में तकनीकी स्टाफ की कमी बताकर वोल्टेज व कटौती की शिकायत टाली जा रही है।",
        ],
        "hinglish": [
            "Mauganj Block mein lineman ki kami ki wajah se voltage fault {days} din se pending hai.",
            "Bijli office mein staff nahi hai bolkar koi lineman bhejne ko taiyar nahi hai.",
        ],
    },
    "PAT_EKYC_SAGAR": {
        "en": [
            "Khurai Block ration card eKYC server throwing timeout error 504 repeatedly; ration stopped.",
            "Biometric eKYC portal sync failing for elderly beneficiaries in Khurai Block for {days} days.",
        ],
        "hi": [
            "खुरई ब्लॉक में राशन कार्ड ई-केवाईसी पोर्टल सर्वर एरर दे रहा है, अनाज वितरण रुका है।",
            "बायोमेट्रिक सिंक फेल होने से पात्र परिवारों का राशन {days} दिनों से अटका है।",
        ],
        "hinglish": [
            "Khurai Block mein ration eKYC portal error 504 aa raha hai, baar-baar reject ho raha hai.",
            "eKYC server sync na hone se ration card hold par daal diya gaya hai.",
        ],
    },
    "PAT_COORD_JABALPUR": {
        "en": [
            "Adhartal Ward-44 road dug by PHED for water pipe {days} days ago; PWD refuses restoration citing inter-department NOC.",
            "Open pipeline trench causing waterlogging and accidents in Adhartal Ward-44 due to PHED-PWD coordination gap.",
        ],
        "hi": [
            "अधारताल वार्ड-44 में पाइपलाइन खुदाई के बाद पीडब्ल्यूडी और पीएचईडी के बीच तालमेल न होने से सड़क खुदी पड़ी है।",
            "दोनों विभाग एक-दूसरे पर फाइल टाल रहे हैं, {days} दिनों से गड्ढा खुला है।",
        ],
        "hinglish": [
            "Adhartal Ward-44 mein PHED ne pipe ke liye road khodi aur PWD repair nahi kar raha.",
            "Department coordination na hone se {days} din se open trench mein paani bhara hai.",
        ],
    },
    "PAT_DRAIN_GWALIOR": {
        "en": [
            "Collapsed culvert and blocked main drain in Morar Ward-22 flooding houses with sewage.",
            "Morar Ward-22 main nali structure broken for {days} days; cleaning alone is not fixing overflow.",
        ],
        "hi": [
            "मोरार वार्ड-22 में मुख्य नाले की पुलिया धंसने से गंदा पानी घरों में घुस रहा है।",
            "नाला संरचना टूटने से {days} दिनों से सीवर ओवरफ्लो हो रहा है।",
        ],
        "hinglish": [
            "Morar Ward-22 mein main nali ka culvert toot gaya hai, sewage road aur gharon mein aa raha hai.",
            "Nali structure collapse hone se {days} din se ganda paani jama hai.",
        ],
    },
}

_SAMPLE_NAMES_EN = [
    "Ramesh Sharma",
    "Sunita Verma",
    "Rajesh Patel",
    "Anita Tiwari",
    "Mahesh Dubey",
    "Kavita Yadav",
    "Suresh Mishra",
    "Priya Thakur",
]
_SAMPLE_NAMES_HI = [
    "रमेश शर्मा",
    "सुनीता वर्मा",
    "राजेश पटेल",
    "अनीता तिवारी",
    "महेश दुबे",
    "कविता यादव",
]
_SAMPLE_COLONIES = [
    "Shivaji Nagar",
    "Arera Colony",
    "Patel Mohalla",
    "Shastri Nagar",
    "Subhash Colony",
    "Gandhi Vihar",
]

_NORMAL_RESOLUTION_NOTES = {
    "en": [
        "Field technician visited site, repaired fault, and verified with citizen.",
        "Team inspected issue and completed restoration work.",
        "Resolved after replacing faulty component and testing supply.",
    ],
    "hi": [
        "मैदानी अमले द्वारा मौके पर जाकर मरम्मत कार्य पूर्ण किया गया एवं पुष्टि ली गई।",
        "तकनीकी टीम ने निरीक्षण कर समस्या का स्थायी निराकरण किया।",
    ],
    "hinglish": [
        "Field team ne spot visit karke problem theek kar di aur check kar liya.",
        "Site inspection ke baad kaam poora kar diya gaya.",
    ],
}

_FAKE_CLOSURE_NOTES = [
    "Samasya ka nirakaran phone par kar diya gaya.",
    "Closed after telephonic contact with complainant; no site visit logged.",
    "शिकायतकर्ता से फोन पर बात कर प्रकरण बंद किया गया।",
]


@dataclass(frozen=True)
class GeneratedRecord:
    """Intermediate de-identified grievance record ready for database persistence."""

    id: str
    redacted_text: str
    inputs_hash: str
    pii_redacted_counts: Dict[str, int]
    language: str
    category: str
    sub_category: str
    department: str
    district: str
    block_ward: str
    created_at: datetime
    closed_at: Optional[datetime]
    status: str
    reopen_flag: bool
    repeat_flag: bool
    resolution_note: Optional[str]
    planted_pattern_id: Optional[str]


def _inject_synthetic_pii(
    text: str, lang: str, rng: random.Random
) -> str:
    """Inject synthetic PII into raw complaint text so the redactor is exercised on every run."""
    roll = rng.random()
    if roll > 0.38:
        return text

    parts = [text]
    if rng.random() < 0.70:
        mobile = f"{rng.choice(['6', '7', '8', '9'])}{rng.randint(100000000, 999999999)}"
        if lang == "hi":
            parts.append(f"मोबाइल {mobile}")
        elif lang == "hinglish":
            parts.append(f"mera mob +91-{mobile}")
        else:
            parts.append(f"Contact +91 {mobile}")

    if rng.random() < 0.45:
        if lang == "hi":
            parts.append(f"मेरा नाम {rng.choice(_SAMPLE_NAMES_HI)} है")
        elif lang == "hinglish":
            parts.append(f"mera naam {rng.choice(_SAMPLE_NAMES_EN)} hai")
        else:
            parts.append(f"My name is {rng.choice(_SAMPLE_NAMES_EN)}")

    if rng.random() < 0.35:
        hno = rng.randint(10, 450)
        colony = rng.choice(_SAMPLE_COLONIES)
        if lang == "hi":
            parts.append(f"मकान नं. {hno}, {colony}")
        else:
            parts.append(f"H.No. {hno}, {colony}")

    if rng.random() < 0.20:
        aadhaar = f"{rng.randint(2000, 9999)} {rng.randint(1000, 9999)} {rng.randint(1000, 9999)}"
        if lang == "hi":
            parts.append(f"आधार {aadhaar}")
        else:
            parts.append(f"Aadhaar {aadhaar}")

    return " | ".join(parts)


def _pick_language(rng: random.Random) -> str:
    r = rng.random()
    if r < 0.34:
        return "hi"
    if r < 0.68:
        return "hinglish"
    return "en"


def _build_background_record(
    idx: int,
    spec: SubCategorySpec,
    rng: random.Random,
) -> GeneratedRecord:
    loc = rng.choice(MP_LOCATIONS)
    lang = _pick_language(rng)
    days_open_hint = rng.randint(2, 18)
    raw_body = rng.choice(_SUBCATEGORY_TEMPLATES[spec.sub_category][lang]).format(
        days=days_open_hint
    )
    raw_full = _inject_synthetic_pii(raw_body, lang, rng)
    redacted = redact_text(raw_full)

    day_offset = rng.randint(0, TOTAL_DAYS - 1)
    created_at = BASE_START_DATE + timedelta(
        days=day_offset,
        hours=rng.randint(0, 14),
        minutes=rng.randint(0, 59),
    )

    sla = SLA_BY_SUBCATEGORY[spec.sub_category]
    is_repeat = rng.random() < 0.08
    is_reopen = is_repeat and (rng.random() < 0.45)

    # Background closure distribution (~82% closed unless very recent)
    days_remaining = TOTAL_DAYS - day_offset
    if days_remaining <= 2 and rng.random() < 0.7:
        status = "Open"
        closed_at = None
        note = None
    elif rng.random() < 0.84:
        close_days = max(1, int(rng.gauss(sla * 0.85, max(1.0, sla * 0.35))))
        if day_offset + close_days >= TOTAL_DAYS:
            status = "In Progress"
            closed_at = None
            note = None
        else:
            closed_at = created_at + timedelta(days=close_days, hours=rng.randint(1, 10))
            status = "Reopened" if is_reopen else "Closed"
            raw_note = rng.choice(_NORMAL_RESOLUTION_NOTES[lang])
            note = redact_text(raw_note).redacted_text
    else:
        status = "In Progress" if rng.random() < 0.6 else "Open"
        closed_at = None
        note = None

    return GeneratedRecord(
        id=f"CM181-2026-{idx:06d}",
        redacted_text=redacted.redacted_text,
        inputs_hash=redacted.inputs_hash,
        pii_redacted_counts=redacted.counts,
        language=lang,
        category=spec.category,
        sub_category=spec.sub_category,
        department=spec.department,
        district=loc.district,
        block_ward=loc.block_ward,
        created_at=created_at,
        closed_at=closed_at,
        status=status,
        reopen_flag=is_reopen,
        repeat_flag=is_repeat,
        resolution_note=note,
        planted_pattern_id=None,
    )


def _build_planted_record(
    idx: int,
    pat: PlantedPatternSpec,
    rng: random.Random,
) -> GeneratedRecord:
    lang = _pick_language(rng)
    days_open_hint = rng.randint(4, 21)
    raw_body = rng.choice(_PLANTED_TEMPLATES[pat.pattern_id][lang]).format(
        days=days_open_hint
    )
    raw_full = _inject_synthetic_pii(raw_body, lang, rng)
    redacted = redact_text(raw_full)

    day_offset = rng.randint(pat.start_day, pat.end_day)
    created_at = BASE_START_DATE + timedelta(
        days=day_offset,
        hours=rng.randint(0, 12),
        minutes=rng.randint(0, 59),
    )

    sla = SLA_BY_SUBCATEGORY[pat.sub_category]
    rc = pat.root_cause_type

    if rc == "closure_without_resolution":
        close_days = rng.randint(1, 2)
        closed_at = created_at + timedelta(days=close_days, hours=3)
        is_reopen = rng.random() < 0.65
        is_repeat = rng.random() < 0.85
        status = "Reopened" if is_reopen else "Closed"
        note = redact_text(rng.choice(_FAKE_CLOSURE_NOTES)).redacted_text
    elif rc == "resource_gap":
        is_repeat = rng.random() < 0.62
        is_reopen = rng.random() < 0.30
        if rng.random() < 0.65:
            close_days = rng.randint(sla + 4, sla + 15)
            if day_offset + close_days < TOTAL_DAYS:
                closed_at = created_at + timedelta(days=close_days)
                status = "Reopened" if is_reopen else "Closed"
                note = redact_text("Delayed due to technician/staff shortage in block.").redacted_text
            else:
                closed_at = None
                status = "In Progress"
                note = None
        else:
            closed_at = None
            status = "Open"
            note = None
    elif rc == "process_failure":
        is_repeat = rng.random() < 0.72
        is_reopen = rng.random() < 0.42
        close_days = rng.randint(sla + 2, sla + 10)
        if day_offset + close_days < TOTAL_DAYS and rng.random() < 0.75:
            closed_at = created_at + timedelta(days=close_days)
            status = "Reopened" if is_reopen else "Closed"
            note = redact_text("Portal sync / eKYC verification error; advised resubmission.").redacted_text
        else:
            closed_at = None
            status = "In Progress"
            note = None
    elif rc == "coordination_gap":
        is_repeat = rng.random() < 0.68
        is_reopen = rng.random() < 0.38
        if rng.random() < 0.55 and day_offset + sla + 6 < TOTAL_DAYS:
            closed_at = created_at + timedelta(days=rng.randint(sla + 3, sla + 12))
            status = "Reopened" if is_reopen else "Closed"
            note = redact_text("Transferred between PHED and PWD for joint restoration NOC.").redacted_text
        else:
            closed_at = None
            status = "In Progress"
            note = None
    else:  # infrastructure_fault
        is_repeat = rng.random() < 0.78
        is_reopen = rng.random() < 0.45
        if rng.random() < 0.72 and day_offset + sla + 2 < TOTAL_DAYS:
            closed_at = created_at + timedelta(days=rng.randint(3, sla + 5))
            status = "Reopened" if is_reopen else "Closed"
            note = redact_text("Temporary patch done; major structural replacement pending.").redacted_text
        else:
            closed_at = None
            status = "Open"
            note = None

    return GeneratedRecord(
        id=f"CM181-2026-{idx:06d}",
        redacted_text=redacted.redacted_text,
        inputs_hash=redacted.inputs_hash,
        pii_redacted_counts=redacted.counts,
        language=lang,
        category=pat.category,
        sub_category=pat.sub_category,
        department=pat.department,
        district=pat.district,
        block_ward=pat.block_ward,
        created_at=created_at,
        closed_at=closed_at,
        status=status,
        reopen_flag=is_reopen,
        repeat_flag=is_repeat,
        resolution_note=note,
        planted_pattern_id=pat.pattern_id,
    )


def generate_synthetic_grievances(
    total_count: int = 20000,
    seed: int = 42,
) -> List[GeneratedRecord]:
    """Generate deterministic, PII-redacted synthetic grievances with planted patterns.

    Args:
        total_count: Total number of grievances to synthesize (default 20,000).
        seed: Random seed for reproducibility.

    Returns:
        List of GeneratedRecord instances sorted chronologically by created_at.
    """
    rng = random.Random(seed)
    records: List[GeneratedRecord] = []
    idx = 1

    # 1. Generate planted root-cause pattern grievances (scaled if total_count < 20000)
    scale = min(1.0, total_count / 20000.0)
    for pat in PLANTED_PATTERNS:
        pat_count = max(10, int(round(pat.target_count * scale)))
        for _ in range(pat_count):
            records.append(_build_planted_record(idx, pat, rng))
            idx += 1

    # 2. Fill remainder with background complaints across all MP districts & categories
    remaining = max(0, total_count - len(records))
    for _ in range(remaining):
        spec = rng.choice(SUBCATEGORY_SPECS)
        records.append(_build_background_record(idx, spec, rng))
        idx += 1

    records.sort(key=lambda r: r.created_at)
    # Re-assign sequential IDs in chronological order
    chronological: List[GeneratedRecord] = []
    for seq, rec in enumerate(records, start=1):
        chronological.append(
            GeneratedRecord(
                id=f"CM181-2026-{seq:06d}",
                redacted_text=rec.redacted_text,
                inputs_hash=rec.inputs_hash,
                pii_redacted_counts=rec.pii_redacted_counts,
                language=rec.language,
                category=rec.category,
                sub_category=rec.sub_category,
                department=rec.department,
                district=rec.district,
                block_ward=rec.block_ward,
                created_at=rec.created_at,
                closed_at=rec.closed_at,
                status=rec.status,
                reopen_flag=rec.reopen_flag,
                repeat_flag=rec.repeat_flag,
                resolution_note=rec.resolution_note,
                planted_pattern_id=rec.planted_pattern_id,
            )
        )
    return chronological


def persist_grievances(session: Session, records: Sequence[GeneratedRecord]) -> int:
    """Bulk-insert de-identified grievance records into the database."""
    mappings = [
        {
            "id": r.id,
            "redacted_text": r.redacted_text,
            "normalized_text": None,
            "inputs_hash": r.inputs_hash,
            "pii_redacted_counts": r.pii_redacted_counts,
            "language": r.language,
            "category": r.category,
            "sub_category": r.sub_category,
            "predicted_category": None,
            "predicted_sub_category": None,
            "department": r.department,
            "district": r.district,
            "block_ward": r.block_ward,
            "created_at": r.created_at,
            "closed_at": r.closed_at,
            "status": r.status,
            "reopen_flag": r.reopen_flag,
            "repeat_flag": r.repeat_flag,
            "resolution_note": r.resolution_note,
            "planted_pattern_id": r.planted_pattern_id,
            "thread_id": None,
            "cluster_id": None,
        }
        for r in records
    ]
    session.bulk_insert_mappings(Grievance, mappings)
    return len(mappings)
