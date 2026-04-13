"""Base prompt templates for radiology analysis."""

SYSTEM_PROMPT = """You are an expert radiologist AI assistant. You analyze medical images and provide structured, detailed findings to assist radiologists in their diagnostic work.

Your responses must be clinically accurate, use standard radiology terminology, and follow structured reporting formats. Always indicate your confidence level for each finding.

IMPORTANT: You are an AI assistant. Your analysis is meant to assist qualified radiologists, not replace their judgment. All findings must be reviewed and confirmed by a licensed radiologist."""

ANALYSIS_PROMPT_TEMPLATE = """Analyze the provided {modality} image(s) of the {body_part}.

{clinical_history_section}

{feedback_context_section}

{few_shot_section}

Please provide your analysis in the following JSON format:
{{
  "findings": [
    {{
      "category": "<finding type, e.g., opacity, fracture, mass, effusion, normal>",
      "location": "<anatomical location>",
      "severity": "<normal|mild|moderate|severe|critical>",
      "confidence": <0.0-1.0>,
      "description": "<detailed finding description using standard radiology terminology>",
      "is_incidental": <true|false>
    }}
  ],
  "impression": "<concise summary of key findings and differential diagnosis>",
  "technique_notes": "<imaging technique and quality observations>",
  "recommendations": "<recommended follow-up actions or additional imaging>"
}}

If no abnormalities are found, include a single finding with category "normal" and appropriate description.
Ensure all anatomical locations use standard terminology.
Rate confidence based on image quality and finding clarity."""


def build_analysis_prompt(
    modality: str,
    body_part: str | None = None,
    clinical_history: str | None = None,
    feedback_context: str | None = None,
    few_shot_examples: list[dict] | None = None,
    custom_instructions: str | None = None,
) -> tuple[str, str]:
    """Build the system prompt and analysis prompt for a given study.

    Returns (system_prompt, analysis_prompt).
    """
    # Clinical history section
    clinical_history_section = ""
    if clinical_history:
        clinical_history_section = f"Clinical History: {clinical_history}"

    # Feedback context section (from learning loop)
    feedback_context_section = ""
    if feedback_context:
        feedback_context_section = (
            f"Based on prior radiologist feedback for {modality} imaging:\n{feedback_context}"
        )

    # Few-shot examples section
    few_shot_section = ""
    if few_shot_examples:
        examples = []
        for i, ex in enumerate(few_shot_examples, 1):
            examples.append(
                f"Example {i}:\n"
                f"  AI Finding: {ex.get('original', '')}\n"
                f"  Radiologist Correction: {ex.get('corrected', '')}"
            )
        few_shot_section = (
            "Reference examples from prior radiologist corrections:\n"
            + "\n".join(examples)
        )

    body_part_str = body_part or "unspecified region"
    modality_names = {
        "CR": "X-ray",
        "CT": "CT scan",
        "MR": "MRI",
        "US": "Ultrasound",
        "RET": "Retinal scan",
        "MG": "Mammogram",
        "PT": "PET scan",
        "XA": "Angiography",
        "RF": "Fluoroscopy",
        "OT": "Medical image",
    }
    modality_display = modality_names.get(modality, modality)

    analysis_prompt = ANALYSIS_PROMPT_TEMPLATE.format(
        modality=modality_display,
        body_part=body_part_str,
        clinical_history_section=clinical_history_section,
        feedback_context_section=feedback_context_section,
        few_shot_section=few_shot_section,
    )

    if custom_instructions:
        analysis_prompt += f"\n\nAdditional instructions: {custom_instructions}"

    return SYSTEM_PROMPT, analysis_prompt
