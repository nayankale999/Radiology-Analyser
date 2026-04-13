"""Retinal scan specific prompt enhancements."""

RETINA_CHECKLIST = """
For this retinal scan, systematically evaluate:
1. **Optic disc**: Cup-to-disc ratio, disc margins, pallor, swelling
2. **Macula**: Macular edema, drusen, pigmentary changes, hemorrhages
3. **Vessels**: Arteriovenous ratio, vessel tortuosity, nipping, neovascularization
4. **Retinal layers**: Detachment, thinning, holes, tears (if OCT)
5. **Hemorrhages**: Location (preretinal, intraretinal, subretinal), pattern (dot-blot, flame)
6. **Exudates**: Hard exudates, cotton wool spots
7. **Overall assessment**: Diabetic retinopathy staging, glaucoma risk, AMD classification
"""


def get_retina_prompt_addition() -> str:
    return RETINA_CHECKLIST
