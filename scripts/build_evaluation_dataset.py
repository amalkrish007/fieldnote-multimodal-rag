"""Build a verified Phase 2 evaluation dataset from the indexed manuals.

Reference answers and page numbers are taken from extracted PDF/TXT text.
This script does not invent unsupported facts.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = (ROOT / "data" / "raw" / "manuals" / "daikin_service_manual.pdf").resolve()
TXT = (ROOT / "data" / "raw" / "manuals" / "sample_high_pressure.txt").resolve()
OUT = ROOT / "data" / "evaluation" / "questions.jsonl"


def doc_id_for(path: Path) -> str:
    return f"doc:{hashlib.sha256(str(path).encode('utf-8')).hexdigest()[:16]}"


PDF_ID = doc_id_for(PDF)
TXT_ID = doc_id_for(TXT)


def q(
    question_id: str,
    question: str,
    reference_answer: str,
    *,
    pages: list[int] | None,
    category: str,
    difficulty: str = "medium",
    answerable: bool = True,
    filename: str = "daikin_service_manual.pdf",
    document_id: str | None = None,
    chunk_ids: list[str] | None = None,
) -> dict:
    return {
        "question_id": question_id,
        "question": question,
        "reference_answer": reference_answer,
        "expected_document_id": document_id if document_id is not None else (PDF_ID if answerable else None),
        "expected_filename": filename if answerable else None,
        "expected_page_numbers": pages or [],
        "expected_chunk_ids": chunk_ids or [],
        "category": category,
        "difficulty": difficulty,
        "answerable": answerable,
    }


QUESTIONS = [
    q(
        "Q001",
        "Who is this Daikin service manual intended for?",
        "It is to be used by qualified, professionally trained HVAC technicians only.",
        pages=[1],
        category="equipment",
        difficulty="easy",
    ),
    q(
        "Q002",
        "What refrigerant do the DCG/DCC/DCH commercial package units in this manual use?",
        "R-410A refrigerant.",
        pages=[1],
        category="refrigeration",
        difficulty="easy",
    ),
    q(
        "Q003",
        "What tonnage range and product families are covered by this service manual?",
        "DCG Gas Electric / DCC Cooling / DCH Heat Pumps commercial package units, 3–6 tons and accessories.",
        pages=[1],
        category="equipment",
        difficulty="easy",
    ),
    q(
        "Q004",
        "What is the Daikin consumer information toll-free phone number listed in the manual (U.S. only)?",
        "1-855-770-5678 (U.S. only).",
        pages=[2],
        category="equipment",
        difficulty="easy",
    ),
    q(
        "Q005",
        "According to the important notices, what combustible materials warning is given near the appliance?",
        "Do not store combustible materials or use gasoline or other flammable liquids or vapors in the vicinity of this appliance.",
        pages=[2],
        category="maintenance",
        difficulty="easy",
    ),
    q(
        "Q006",
        "Why are hermetic compressor terminals considered vulnerable during installation or maintenance?",
        "Terminals and their dielectric embedment can be damaged by careless installation/maintenance or by internal electrical short circuits from excessive system contaminants, which may cause terminals to be expelled and vent refrigerant.",
        pages=[3],
        category="electrical",
        difficulty="medium",
    ),
    q(
        "Q007",
        "What safe refrigerant handling warning appears on page 3?",
        "To avoid possible injury, explosion or death, practice safe handling of refrigerants.",
        pages=[3],
        category="refrigeration",
        difficulty="easy",
    ),
    q(
        "Q008",
        "In the product identification model number, what does brand code D mean?",
        "D stands for Daikin.",
        pages=[4],
        category="equipment",
        difficulty="easy",
    ),
    q(
        "Q009",
        "What does application code C mean in the product identification scheme?",
        "C means Cooling.",
        pages=[4],
        category="equipment",
        difficulty="easy",
    ),
    q(
        "Q010",
        "What does application code H mean in the product identification scheme?",
        "H means Heat Pump.",
        pages=[4],
        category="equipment",
        difficulty="easy",
    ),
    q(
        "Q011",
        "What nominal gross cooling capacity does code 036 represent?",
        "3 tons.",
        pages=[4],
        category="equipment",
        difficulty="easy",
    ),
    q(
        "Q012",
        "What refrigerant do DCH***XXX**XXX models use?",
        "These units have R410A refrigerant.",
        pages=[5],
        category="refrigeration",
        difficulty="easy",
    ),
    q(
        "Q013",
        "What is the description of model family DCH[036-060]XXX1DXXXAA?",
        "Light Commercial Package Heat Pump, multiposition heat pump units, 208V-230V 1 Phase Direct Drive; initial release of Daikin branded models.",
        pages=[5],
        category="equipment",
        difficulty="medium",
    ),
    q(
        "Q014",
        "What is special about the initial release of DCC060XXX1DXXXAA?",
        "It is a light commercial package cooler, multiposition cooling, 208-230V 1 Phase Direct Drive, initial release of 5 ton models with 5mm condenser coils and Broad Ocean Digi Motor.",
        pages=[6],
        category="equipment",
        difficulty="hard",
    ),
    q(
        "Q015",
        "Do DCG***XXX**XXX gas/electric units use R410A?",
        "Yes. These units have R410A refrigerant.",
        pages=[8],
        category="refrigeration",
        difficulty="easy",
    ),
    q(
        "Q016",
        "Before installing the unit, what must be removed according to the product design notes?",
        "Remove wood shipping rails prior to installation of the unit.",
        pages=[11],
        category="maintenance",
        difficulty="easy",
    ),
    q(
        "Q017",
        "How must the unit be mounted for proper flame pattern and condensate drainage?",
        "The unit must be mounted level.",
        pages=[11],
        category="maintenance",
        difficulty="easy",
    ),
    q(
        "Q018",
        "What clearance requirement is stated for the flue outlet relative to openings into a building?",
        "The flue outlet must be at least 12 inches from any opening through which flue gases could enter a building, and at least three feet above any forced air inlet located within ten feet.",
        pages=[11],
        category="maintenance",
        difficulty="medium",
    ),
    q(
        "Q019",
        "Why should the unit not be located where outdoor combustion air is frequently contaminated by chlorine or fluorine compounds?",
        "To avoid possible corrosion of the heat exchanger.",
        pages=[11],
        category="maintenance",
        difficulty="medium",
    ),
    q(
        "Q020",
        "For roof curb installations, whose guidelines should curb installations follow in addition to local codes?",
        "The established guidelines of the National Roofing Contractors Association.",
        pages=[12],
        category="maintenance",
        difficulty="medium",
    ),
    q(
        "Q021",
        "In cooling mode, how does the restrictor orifice assembly meter refrigerant?",
        "In the cooling mode the orifice is pushed into its seat forcing refrigerant to flow through the metered hole in the center of the orifice.",
        pages=[16],
        category="refrigeration",
        difficulty="medium",
    ),
    q(
        "Q022",
        "What expansion devices may be used depending on model for DCC/DCG package units?",
        "Either a thermostatic expansion valve or restrictor orifice assembly may be used depending on model.",
        pages=[16],
        category="refrigeration",
        difficulty="medium",
    ),
    q(
        "Q023",
        "What ignition system do DCG units use and what spark voltage is provided?",
        "DCG units are equipped with a direct spark ignition (DSI) system; ignition is provided by a 22,000 volt electronic spark.",
        pages=[18],
        category="electrical",
        difficulty="medium",
    ),
    q(
        "Q024",
        "What happens if flame is lost in the DCG direct spark ignition system?",
        "A flame sensor monitors for the presence of flame and closes the gas valve if flame is lost.",
        pages=[18],
        category="electrical",
        difficulty="medium",
    ),
    q(
        "Q025",
        "Why should night setback thermostats without a common terminal be avoided with the ignition control?",
        "Some night setback thermostats use a power-robbing circuit in the off cycle to maintain batteries; this may interfere with the ignition control module and should not be used.",
        pages=[18],
        category="electrical",
        difficulty="hard",
    ),
    q(
        "Q026",
        "What are the natural gas inlet pressure limits?",
        "Natural gas minimum 5.0 in. W.C., maximum 10.0 in. W.C.",
        pages=[19],
        category="equipment",
        difficulty="medium",
    ),
    q(
        "Q027",
        "What are the propane inlet gas pressure limits?",
        "Propane minimum 11.0 in. W.C., maximum 14.0 in. W.C.",
        pages=[19],
        category="equipment",
        difficulty="medium",
    ),
    q(
        "Q028",
        "What must be obtained when using propane gas alone or at higher altitudes?",
        "Obtain and install the proper conversion kit(s). High altitude kits are for U.S. installations only and are not approved for use in Canada.",
        pages=[19],
        category="maintenance",
        difficulty="hard",
    ),
    q(
        "Q029",
        "When pressure testing the gas supply above 1/2 PSIG, what must be done with the unit and shut-off valve?",
        "The unit and its shut-off valve must be disconnected from the gas supply during pressure testing at test pressures in excess of 1/2 PSIG (3.48 kPa).",
        pages=[20],
        category="maintenance",
        difficulty="hard",
    ),
    q(
        "Q030",
        "Why is a match or open flame prohibited when testing for gas leaks?",
        "Because of the danger of explosion or fire; never use a match or open flame to test for leaks.",
        pages=[20],
        category="troubleshooting",
        difficulty="easy",
    ),
    q(
        "Q031",
        "Why does the manual recommend a gas detecting warning device for propane piping routed through excavated or confined spaces?",
        "Propane gas is heavier than air and can settle in low areas; odorant may fade making leaks undetectable except with a warning device.",
        pages=[21],
        category="troubleshooting",
        difficulty="medium",
    ),
    q(
        "Q032",
        "What gas connection pipe size is specified for DCG036 through 072 units on 045 to 140 mBH units?",
        "1/2 inch NPT.",
        pages=[22],
        category="equipment",
        difficulty="medium",
    ),
    q(
        "Q033",
        "Are natural and propane fuels interchangeable in these furnaces without conversion?",
        "No. Units are specifically constructed for only one fuel; fuels are NOT interchangeable, though conversion is possible with the proper kit.",
        pages=[22],
        category="equipment",
        difficulty="medium",
    ),
    q(
        "Q034",
        "How must gas appliances above 2000 feet elevation be derated?",
        "Gas appliances located more than 2000 feet above sea level must be derated 4% per 1000 feet of total elevation.",
        pages=[25],
        category="maintenance",
        difficulty="hard",
    ),
    q(
        "Q035",
        "What is the factory blower-off delay setting on the ignition control board, and what alternate jumper settings exist?",
        "Factory set at 150 seconds; can also be set to 120 or 135 seconds by placing the jumper on the desired setting.",
        pages=[25],
        category="electrical",
        difficulty="medium",
    ),
    q(
        "Q036",
        "Do the three high temperature limit controls shut down the ventermotor when they shut down the burner?",
        "No. They can shut down the burner but do not shut down the ventermotor.",
        pages=[26],
        category="troubleshooting",
        difficulty="medium",
    ),
    q(
        "Q037",
        "What is the first step listed for unit shutdown?",
        "Set the thermostat to lowest setting.",
        pages=[26],
        category="maintenance",
        difficulty="easy",
    ),
    q(
        "Q038",
        "Where is the automatic reset high limit control (LS) located and what does it protect against?",
        "Located in the burner compartment on the heat exchanger; it cycles the furnace off if temperature exceeds 100°F plus maximum rise.",
        pages=[26],
        category="troubleshooting",
        difficulty="hard",
    ),
    q(
        "Q039",
        "What typically causes elevated temperatures at the auxiliary high limit control (ALS)?",
        "Elevated temperatures at the control are normally caused by blower failure.",
        pages=[26],
        category="troubleshooting",
        difficulty="medium",
    ),
    q(
        "Q040",
        "In heat pump cooling cycle operation, how does the manual say it compares to a summer air conditioner?",
        "When the heat pump is in the cooling cycle, it operates exactly as a Summer Air Conditioner unit.",
        pages=[27],
        category="refrigeration",
        difficulty="medium",
    ),
    q(
        "Q041",
        "What defrost timing periods may be selected on the defrost control board?",
        "Defrost timing periods of 30, 60 and 90 minutes may be selected by connecting the circuit board jumper to 30, 60 and 90 respectively.",
        pages=[28],
        category="electrical",
        difficulty="medium",
    ),
    q(
        "Q042",
        "Approximately at what sensor temperatures does the defrost timing accumulate and then terminate?",
        "Accumulation starts when the sensor closes at approximately 31°F; when the sensor opens at approximately 75°F, the defrost cycle is terminated and timing is reset.",
        pages=[28],
        category="refrigeration",
        difficulty="hard",
    ),
    q(
        "Q043",
        "If defrost is not terminated by sensor temperature, what override interrupts the defrost period?",
        "A ten minute override interrupts the unit’s defrost period.",
        pages=[28],
        category="troubleshooting",
        difficulty="medium",
    ),
    q(
        "Q044",
        "How often should routine preventive maintenance inspections be performed according to the scheduled maintenance section?",
        "At least twice a year by qualified service personnel.",
        pages=[29],
        category="maintenance",
        difficulty="easy",
    ),
    q(
        "Q045",
        "List three routine maintenance items called out in the scheduled maintenance section.",
        "Examples from the manual include: tighten belts/set screws/wire connections; clean evaporator and condenser coils; lubricate motor bearings; align/replace belts; replace filters; check condensate drain blockage; check voltages/amperage/temperatures/pressures; check safety controls.",
        pages=[29],
        category="maintenance",
        difficulty="medium",
    ),
    q(
        "Q046",
        "What should burner flames look like during inspection?",
        "Flames should be stable, soft and blue (dust may cause orange tips but must not be yellow), extending directly outward without curling, floating or lifting off.",
        pages=[30],
        category="maintenance",
        difficulty="medium",
    ),
    q(
        "Q047",
        "According to the cooling servicing chart, what is a possible cause if the system will not start related to fuses?",
        "Blown fuse; inspect fuse size and type (service procedure S-1).",
        pages=[31],
        category="troubleshooting",
        difficulty="medium",
    ),
    q(
        "Q048",
        "If the compressor will not start but the fan runs, which electrical checks does the analysis guide associate with shorted or broken wires?",
        "Test circuits with an ohmmeter (service procedures S-2, S-3).",
        pages=[31],
        category="electrical",
        difficulty="hard",
    ),
    q(
        "Q049",
        "For a no-heat complaint where the burner won't ignite, what does the guide list for a faulty thermostat?",
        "Check thermostat (service procedure S-3).",
        pages=[32],
        category="troubleshooting",
        difficulty="medium",
    ),
    q(
        "Q050",
        "In S-1 checking voltage, where should voltage be measured on single-phase units at the contactor?",
        "Measure the voltage across terminals L1 and L2 of the contactor for single phase units.",
        pages=[34],
        category="electrical",
        difficulty="medium",
    ),
    q(
        "Q051",
        "What thermostat wire gauge is required for a 50-foot run according to the thermostat wire sizing chart?",
        "Minimum copper wire gauge 16 AWG.",
        pages=[35],
        category="electrical",
        difficulty="medium",
    ),
    q(
        "Q052",
        "According to the sample high-pressure guide, why may unit 7 trip on high pressure?",
        "Unit 7 may trip on high pressure when the condenser coil is blocked by debris.",
        pages=[1],
        category="troubleshooting",
        difficulty="easy",
        filename="sample_high_pressure.txt",
        document_id=TXT_ID,
    ),
    q(
        "Q053",
        "What should technicians verify if a unit trips on high pressure due to condenser issues per the sample guide?",
        "Inspect airflow across the outdoor coil and verify condenser fan motor operation; if the fan is not running, replace the motor and clear coil fins before resetting the pressure switch.",
        pages=[1],
        category="troubleshooting",
        difficulty="medium",
        filename="sample_high_pressure.txt",
        document_id=TXT_ID,
    ),
    # Unanswerable: information not present in the indexed corpus
    q(
        "Q054",
        "What is the exact SEER2 seasonal efficiency rating for model DCC060XXX1DXXXAA?",
        "The indexed corpus does not provide a SEER2 rating for model DCC060XXX1DXXXAA.",
        pages=None,
        category="unanswerable",
        difficulty="medium",
        answerable=False,
        filename="",
        document_id="",
    ),
    q(
        "Q055",
        "What is the warranty labor reimbursement rate in USD for a failed compressor under this manual?",
        "The indexed corpus does not include warranty labor reimbursement rates.",
        pages=None,
        category="unanswerable",
        difficulty="easy",
        answerable=False,
        filename="",
        document_id="",
    ),
]


def main() -> None:
    # Normalize unanswerable records
    records = []
    for item in QUESTIONS:
        if not item["answerable"]:
            item["expected_document_id"] = None
            item["expected_filename"] = None
            item["expected_page_numbers"] = []
            item["expected_chunk_ids"] = []
        records.append(item)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=True) + "\n")

    print(f"Wrote {len(records)} questions to {OUT}")
    print(f"PDF document_id={PDF_ID}")
    print(f"TXT document_id={TXT_ID}")
    print(
        "categories",
        {c: sum(1 for r in records if r["category"] == c) for c in sorted({r['category'] for r in records})},
    )


if __name__ == "__main__":
    main()
