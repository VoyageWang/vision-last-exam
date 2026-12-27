# Provenance & Verification — `med-dental-fdi-001`

- **Source**: DENTEX Challenge 2023 (`train_quadrant_enumeration_disease.json` triple-annotated clinical gold standard), Zenodo record [`7812323`](https://doi.org/10.5281/zenodo.7812323), **CC BY 4.0**.
- **Clinical ground truth**: Specialist triple-level annotations specifying each abnormal tooth's exact bounding box, 2-digit FDI permanent tooth code (`11..48`), and 4-class radiographic diagnosis (`impacted`, `caries`, `deep_caries`, `periapical_lesion`).
- **Privacy & sanitization**:
  - Outer machine borders and orientation labels (`[W//10, 0, W - W//10, H - 90)`) cropped prior to `2048×1024` lossless grayscale export; zero patient names, hospital IDs, or EXIF/PNG text chunks.
  - OpenCV YuNet `face_detection_yunet_2023mar.onnx` scan at threshold `0.50` across all 10 OPGs and 24 patches: **`0` detections**.
- **Uniqueness & solvability**:
  - All 24 `224×224` patches register uniquely to their true `(opg_id, dihedral_from_opg, center_xy)` via 8-way dihedral ZNCC (`peak > 0.995`, margin over second-best `> 0.12`, localization error `<= 1 px` vs. `25.0 px` grading tolerance).
  - Exact FDI numbering requires tracking all 4 quadrants × 8 tooth slots across partially edentulous arches with extracted premolar/molar gaps (e.g., missing `#15` adjacent to `#16` and `#18`) and tilted third molars.
