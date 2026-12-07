from __future__ import annotations

from decimal import Decimal
from pathlib import Path
import shutil
import subprocess
from typing import Any

from backend.financial.engine import format_inr


def build_briefing_scripts(
    settlements: list[dict[str, Any]],
    pending_items: list[str],
    pending_primary_eob: bool = False,
) -> dict[str, str]:
    """Build patient-friendly audio briefing transcripts for Aarav, Priya, and Combined Household."""
    aarav = next((s for s in settlements if s["patient_key"] == "PAT-AARAV"), None)
    priya = next((s for s in settlements if s["patient_key"] == "PAT-PRIYA"), None)

    scripts: dict[str, str] = {}

    if aarav:
        p_pay = format_inr(Decimal(str(aarav["primary_eob"]["primary_payment"])))
        s_pay = format_inr(Decimal(str(aarav["secondary_eob"]["secondary_payment"])))
        pat_liab = format_inr(Decimal(str(aarav["dual_patient_liability"])))
        savings = format_inr(Decimal(str(aarav["patient_savings"])))
        if pending_primary_eob:
            scripts["aarav"] = (
                f"Hello Aarav. For your upcoming ACL reconstruction surgery estimated at {format_inr(Decimal(str(aarav['billed_amount'])))}, "
                f"Plan B with Insurer 2 is your primary insurance because you are the employee policyholder. "
                f"However, the primary insurer API did not return a primary Explanation of Benefits, so secondary coordination "
                f"with Plan A is currently paused in pending status. Your next step is to follow up on Primary Insurer 2 pre-authorization "
                f"and upload the primary EOB once issued."
            )
        else:
            scripts["aarav"] = (
                f"Hello Aarav. Here is your dual insurance summary for your upcoming ACL reconstruction surgery estimated at "
                f"{format_inr(Decimal(str(aarav['billed_amount'])))}. "
                f"Insurer 2 under Plan B pays first because you are the primary employee policyholder, contributing {p_pay}. "
                f"After receiving Plan B's Explanation of Benefits, your secondary coverage under Priya's Plan A with Insurer 1 "
                f"pays an additional {s_pay}. Your expected remaining out-of-pocket responsibility is {pat_liab}, "
                f"saving you {savings} compared to primary coverage alone. "
                f"Pending items: draft pre-authorization letters for both insurers require clinician verification of candidate ICD-10 diagnosis codes."
            )

    if priya:
        p_pay = format_inr(Decimal(str(priya["primary_eob"]["primary_payment"])))
        s_pay = format_inr(Decimal(str(priya["secondary_eob"]["secondary_payment"])))
        pat_liab = format_inr(Decimal(str(priya["dual_patient_liability"])))
        savings = format_inr(Decimal(str(priya["patient_savings"])))
        scripts["priya"] = (
            f"Hello Priya. For your completed physical therapy sessions totaling {format_inr(Decimal(str(priya['billed_amount'])))}, "
            f"your employer policy Plan A with Insurer 1 pays first, covering {p_pay} after deductible and copay rules. "
            f"Your secondary coverage under Aarav's Plan B with Insurer 2 coordinates on the remaining balance and pays {s_pay}. "
            f"Your expected remaining responsibility is {pat_liab}, saving {savings}. "
            f"Important next step: your handwritten clinic invoice is missing explicit CPT and ICD-10 codes. "
            f"Please ask the clinic to verify candidate codes 97161 and 97110 and attach the signed claim-supporting document before submission."
        )

    total_billed = sum((Decimal(str(s["billed_amount"])) for s in settlements), Decimal("0.00"))
    total_prim = sum((Decimal(str(s["primary_eob"]["primary_payment"])) for s in settlements), Decimal("0.00"))
    total_sec = sum((Decimal(str(s["secondary_eob"]["secondary_payment"])) for s in settlements), Decimal("0.00"))
    total_liab = sum((Decimal(str(s["dual_patient_liability"])) for s in settlements), Decimal("0.00"))
    total_sav = sum((Decimal(str(s["patient_savings"])) for s in settlements), Decimal("0.00"))

    pending_summary = (
        "; ".join(pending_items[:3]) if pending_items else "No pending documents."
    )

    scripts["household"] = (
        f"Welcome to your DuCO-Agent household audio briefing for Aarav and Priya Sen. "
        f"Across both medical events, combined expenses total {format_inr(total_billed)}. "
        f"For Aarav's ACL surgery, Plan B with Insurer 2 pays first and Plan A with Insurer 1 acts as secondary. "
        f"For Priya's completed physical therapy, Plan A with Insurer 1 pays first and Plan B acts as secondary. "
        f"Together, primary insurers contribute {format_inr(total_prim)} and secondary coordination adds {format_inr(total_sec)}, "
        f"bringing your combined expected patient liability to {format_inr(total_liab)} and saving {format_inr(total_sav)}. "
        f"Pending actions: {pending_summary}. Please review the draft pre-authorization letters and verify the PT invoice codes before final submission."
    )
    return scripts


def synthesize_audio_file(text: str, out_wav_path: Path) -> dict[str, Any]:
    """
    Generate a playable WAV audio briefing using macOS `say` + `afconvert`,
    falling back to `pyttsx3` or transcript-only + browser Web Speech API fallback.
    """
    out_wav_path.parent.mkdir(parents=True, exist_ok=True)
    say_bin = shutil.which("say")
    afconvert_bin = shutil.which("afconvert")

    if say_bin and afconvert_bin:
        tmp_aiff = out_wav_path.with_suffix(".aiff")
        try:
            subprocess.run([say_bin, "-o", str(tmp_aiff), text], check=True, timeout=30)
            subprocess.run(
                [afconvert_bin, "-f", "WAVE", "-d", "LEI16@22050", str(tmp_aiff), str(out_wav_path)],
                check=True,
                timeout=30,
            )
            if tmp_aiff.exists():
                tmp_aiff.unlink()
            if out_wav_path.exists() and out_wav_path.stat().st_size > 0:
                return {
                    "audio_generated": True,
                    "provider": "macos_say_wav",
                    "file_path": str(out_wav_path),
                    "fallback_mode": "browser_web_speech_available",
                }
        except Exception as exc:
            if tmp_aiff.exists():
                tmp_aiff.unlink()
            return {
                "audio_generated": False,
                "provider": "transcript_and_web_speech_fallback",
                "file_path": None,
                "fallback_reason": str(exc),
                "fallback_mode": "browser_web_speech_api",
            }

    return {
        "audio_generated": False,
        "provider": "transcript_and_web_speech_fallback",
        "file_path": None,
        "fallback_reason": "Local TTS binary unavailable",
        "fallback_mode": "browser_web_speech_api",
    }
