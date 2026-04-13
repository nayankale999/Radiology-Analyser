"""Chest X-ray specific prompt enhancements."""

CHEST_XRAY_CHECKLIST = """
For this chest X-ray, systematically evaluate:
1. **Heart**: Size (cardiothoracic ratio), contour, mediastinal width
2. **Lungs**: Bilateral lung fields for opacities, consolidation, masses, nodules
3. **Pleura**: Pleural effusions, pneumothorax, pleural thickening
4. **Bones**: Ribs, clavicles, spine for fractures or lytic lesions
5. **Soft tissues**: Subcutaneous emphysema, foreign bodies
6. **Diaphragm**: Position, costophrenic angles
7. **Trachea/Mediastinum**: Tracheal deviation, mediastinal masses
8. **Lines/Tubes**: Position of any endotracheal tubes, central lines, chest drains
"""


def get_chest_xray_prompt_addition() -> str:
    return CHEST_XRAY_CHECKLIST
