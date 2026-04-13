"""Brain MRI specific prompt enhancements."""

MRI_BRAIN_CHECKLIST = """
For this brain MRI, systematically evaluate:
1. **Ventricles**: Size, symmetry, periventricular white matter changes
2. **Brain parenchyma**: Signal abnormalities, masses, lesions, edema
3. **Grey-white differentiation**: Loss of differentiation suggesting ischemia
4. **Midline structures**: Shift, falx, septum pellucidum
5. **Posterior fossa**: Cerebellum, brainstem, fourth ventricle
6. **Extra-axial spaces**: Subdural/epidural collections, meningeal enhancement
7. **Skull base**: Sella, pituitary, cavernous sinuses
8. **Vascular**: Flow voids, aneurysms if visible
9. **Orbits and sinuses**: Incidental findings
"""


def get_mri_brain_prompt_addition() -> str:
    return MRI_BRAIN_CHECKLIST
