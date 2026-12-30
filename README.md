# Reskilling and Upskilling in the German Automotive Industry: Data and Code

Research data and Python scripts for the master's thesis **"Digital Transformation and the Skill Gap Challenge: An Analysis of Reskilling and Upskilling Strategies in Automotive Manufacturing Plants"** (FOM Hochschule, December 2026).

The study compares Volkswagen, BMW and Mercedes-Benz between 2015 and 2025 on the basis of their public reports. The thesis itself is not part of this repository.

## Contents

| Folder | Content | In the thesis |
|---|---|---|
| `1_Data/` | Excel master workbook and CSV datasets: 169 verified quantitative observations, 2,757 coded passages, source register, 177 academic records | Appendices A, C and E |
| `2_Comparison/` | Comparison matrix of the three companies, check of its 62 quotations, time series | Appendix D |
| `3_Lexicon_Validation/` | Hand-coded samples and results per theme | Section 3.5, Appendix F |
| `4_Scripts/` | Python scripts and their input lists, including the scripts for figures and tables | Chapter 3 |

**Good starting points:** `1_Data/research_data_master.xlsx` for the data and `1_Data/source_register.csv` for all sources with their official URLs.

## Notes

- **The original reports and articles are not included**, for reasons of size and copyright.
- **The scripts document the procedure.** They expect the original project folder and source documents, so they do not run from this repository alone. The required packages are listed in `4_Scripts/requirements.txt`.
- **Page numbers** are PDF page numbers unless a column states otherwise.
- **E-mail addresses and phone numbers** printed in quoted passages were removed.
- **"Context" labels:** in `extracted_evidence_dataset.csv`, the verified BMW observations on training expenditure and training days and two Volkswagen observations (Faculty 73, Zwickau) carry a "Context" label instead of a theme number. The values are not affected.

## Use

No licence is granted for this repository. Quoted passages and abstracts remain the property of their respective owners.
