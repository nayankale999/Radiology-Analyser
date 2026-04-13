"""CT Chest specific prompt enhancements."""

CT_CHEST_CHECKLIST = """
For this CT chest scan, systematically evaluate:
1. **Lungs**: Parenchymal opacities, ground-glass, consolidation, nodules (size/location), emphysema, fibrosis
2. **Airways**: Trachea, main bronchi, bronchial wall thickening, mucus plugging
3. **Pleura**: Effusions, pneumothorax, pleural thickening/calcification
4. **Mediastinum**: Lymphadenopathy (short axis >10mm), masses, fat stranding
5. **Heart/Pericardium**: Chamber sizes, pericardial effusion, coronary calcification
6. **Great vessels**: Aortic aneurysm, dissection, pulmonary embolism
7. **Chest wall**: Rib fractures, soft tissue masses, breast lesions
8. **Upper abdomen** (if included): Liver, adrenals, upper kidneys
9. **Bones**: Vertebral compression fractures, lytic/blastic lesions
"""


def get_ct_chest_prompt_addition() -> str:
    return CT_CHEST_CHECKLIST
