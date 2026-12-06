# -*- coding: utf-8 -*-
import os
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor


OUT_DIR = Path(
    os.environ.get("ELRO_PRB_DATA_ROOT_U2", ".")
    r"\retention_scaled_small_perturbation\06_manuscript_text"
)


NOTE_MD = OUT_DIR / "Supplementary_Note_6_Hydrological_propagation_uncertainty.md"
NOTE_DOCX = OUT_DIR / "Supplementary_Note_6_Hydrological_propagation_uncertainty.docx"
MAIN_MD = OUT_DIR / "Main_Results_uncertainty_and_source_apportionment_revisions.md"
MAIN_DOCX = OUT_DIR / "Main_Results_uncertainty_and_source_apportionment_revisions.docx"


def style_doc(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.1

    for name, size, color in [
        ("Heading 1", 16, RGBColor(46, 116, 181)),
        ("Heading 2", 13, RGBColor(46, 116, 181)),
        ("Heading 3", 12, RGBColor(31, 77, 120)),
    ]:
        style = styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.color.rgb = color
        style.paragraph_format.space_before = Pt(10)
        style.paragraph_format.space_after = Pt(5)


def add_title(doc: Document, title: str, subtitle: str | None = None) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(title)
    run.bold = True
    run.font.name = "Calibri"
    run.font.size = Pt(16)
    run.font.color.rgb = RGBColor(31, 77, 120)
    if subtitle:
        p = doc.add_paragraph()
        run = p.add_run(subtitle)
        run.italic = True
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor(80, 80, 80)


def add_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    for i, text in enumerate(headers):
        hdr[i].text = text
        for p in hdr[i].paragraphs:
            for run in p.runs:
                run.bold = True
    for row in rows:
        cells = table.add_row().cells
        for i, text in enumerate(row):
            cells[i].text = text
    doc.add_paragraph()


NOTE_TEXT = """# Supplementary Note 6. Hydrological propagation matrix uncertainty

## 6.1 Motivation

The hydrological propagation matrix used in the main attribution analysis is a reduced-form routing operator. It translates nitrogen generated in each LSU-channel unit into downstream channel delivery using fixed branch-level transmission coefficients derived from SWAT channel inflow and outflow. This formulation preserves the spatial topology of the Pearl River network and allows nitrogen chain-based and supply chain-based attribution to be routed through the same physical transport pathway. A potential uncertainty is that the branch-level transmission coefficients are treated as fixed, whereas real river retention can vary with hydrological conditions, residence time, in-stream transformation, sediment interaction and distributary splitting.

We therefore tested whether the main attribution conclusions depend on the fixed-retention assumption. Because the baseline river-unit transmission coefficients are already close to one, directly multiplying transmission coefficients by 0.9 or 1.1 would impose an unrealistically large perturbation. Instead, we perturbed the small retention term itself. This design keeps the experiment at the same order of magnitude as the observed attenuation represented by the propagation matrix.

## 6.2 Retention-scaled perturbation design

For each river unit i, the baseline total outgoing transmission was calculated as the sum of all branch-level transmission coefficients leaving that unit:

T_i = sum_j tau_ij.

The corresponding reduced-form retention was:

r_i = 1 - T_i.

The sensitivity experiment perturbed retention rather than transmission:

r_i* = m_i r_i,

where m_i is the scenario-specific retention multiplier. The perturbed total outgoing transmission was then:

T_i* = 1 - r_i*.

Branch split proportions were preserved by rescaling each branch coefficient proportionally:

tau_ij* = tau_ij T_i* / T_i.

This formulation changes only the magnitude of node-level retention and does not alter the river-network topology or distributary split pattern. The baseline propagation matrix was exactly reproduced before perturbation, with a maximum absolute difference of 0.0 compared with the saved V2 matrix.

## 6.3 Scenario design

We evaluated three classes of hydrological uncertainty. First, all river-unit retention terms were perturbed by -10%, +10%, -20% and +20%. The -10% and -20% cases represent lower retention and higher downstream delivery; the +10% and +20% cases represent higher retention and lower downstream delivery. Second, retention was perturbed by ±10% separately for topological upstream, midstream and downstream river-unit groups, defined by downstream hop-distance terciles to the terminal outlets. Third, spatially heterogeneous scenarios combined upstream, midstream and downstream retention multipliers of 0.9 and 1.1 while preserving the same routing topology.

## 6.4 Baseline retention magnitude

The baseline retention represented by the propagation matrix is small. Across 474 routed river units, mean node-level retention was 0.00275 and median retention was 0.00066. The 90th and 95th percentiles were 0.00501 and 0.00810, respectively. These values show that a retention-scaled perturbation changes branch transmission at the 0.00x scale for most river units, which is consistent with the small in-stream attenuation embedded in the baseline routing operator.

## 6.5 Effect on terminal nitrogen delivery and regional shares

The hydrological sensitivity was small relative to the main attribution signals. Baseline terminal nitrogen delivery was 793.875 Gg N yr-1 under nitrogen chain-based attribution and 572.474 Gg N yr-1 under supply chain-based attribution. Under retention ±10%, terminal delivery was 793.875 ± 0.579 Gg N yr-1 for nitrogen chain-based attribution and 572.475 ± 0.434 Gg N yr-1 for supply chain-based attribution. These correspond to changes of only ±0.073% and ±0.076%, respectively. Under retention ±20%, the corresponding ranges were 793.875 ± 1.157 Gg N yr-1 and 572.475 ± 0.867 Gg N yr-1, or about ±0.146% and ±0.151%.

Regional attribution shares were also stable. In the baseline supply chain-based terminal attribution, upstream demand accounted for 38.292% of delivered nitrogen, Greater Bay Area Core demand accounted for 14.665%, midstream demand accounted for 12.838% and outside-PRB demand accounted for 34.205%. Under global retention ±10%, the half-range of these shares was 0.0003 percentage points for upstream demand, 0.0037 percentage points for Greater Bay Area Core demand, 0.0027 percentage points for midstream demand and 0.0007 percentage points for outside-PRB demand. Across all spatially heterogeneous retention scenarios, maximum absolute deviations remained below 0.008 percentage points for upstream and Greater Bay Area Core demand and below 0.002 percentage points for outside-PRB demand.

## 6.6 Effect on H1/H2 hotspot attribution and top source cities

We further propagated the retention-scaled sensitivity to the existing cumulative hotspot attribution as a delivery-rescaled robustness screen. This step does not rerun the ocean model; it tests whether the H1/H2 attribution structure would change if city-level delivered nitrogen were perturbed by the revised hydrological routing operator.

For supply chain-based eutrophication hotspots, H1 and H2 attribution totals changed by about ±0.074% under retention ±10% and about ±0.149% under retention ±20%. For supply chain-based hypoxia hotspots, H1 and H2 attribution totals changed by about ±0.074% under retention ±10% and about ±0.149% under retention ±20%. Regional shares within H1 and H2 changed only at the third decimal place. Nanning remained the largest demand-linked contributor in all eutrophication and hypoxia hotspot scenarios.

The city ranking was fully stable. Under nitrogen chain-based attribution, Baise remained the top source city in every retention perturbation scenario. Under supply chain-based attribution, Nanning remained the top demand-linked city in every scenario. The overlap of the top ten contributing cities was 10 out of 10 across all scenarios for both attribution perspectives.

## 6.7 Interpretation

These results indicate that the main conclusions are not driven by the fixed-retention assumption in the hydrological propagation matrix. When uncertainty is applied to retention at the same order of magnitude as the observed river-unit attenuation, terminal nitrogen delivery, regional contribution shares, H1/H2 hotspot attribution and top city rankings remain stable. The propagation matrix should therefore be interpreted as a reduced-form routing operator rather than as an explicit reaction-kinetic model, but the attribution conclusions are robust to plausible perturbations of this routing operator.
"""


MAIN_TEXT = """# Results uncertainty insertions and source-apportionment revision suggestions

## A. Recommended uncertainty wording for the Results section

The hydrological uncertainty should be introduced once in the Results where river-network accumulation is first reported, and then referenced briefly when discussing terminal regional shares and H1/H2 hotspots. The suggested wording below uses the retention-scaled U2 results, not the earlier direct transmission-coefficient stress test.

### Insert after the current Figure 1 river-accumulation sentence

Current sentence:

Riverine nitrogen accumulates progressively downstream, increasing from 276.8 Gg in the upstream channel to 486.0 Gg in the midstream reach and 794.0 Gg at the deltaic outlets.

Suggested replacement:

Riverine nitrogen accumulates progressively downstream, increasing from 276.8 Gg in the upstream channel to 486.0 Gg in the midstream reach and 794.0 Gg at the deltaic outlets (793.9 ± 0.6 Gg under river-retention ±10% and 793.9 ± 1.2 Gg under river-retention ±20%; Supplementary Note 6).

### Insert in the paragraph reporting GBA Core and outside-PRB supply-chain shares

Suggested replacement for the share sentence:

At the deltaic outlets, Greater Bay Area Core cities increase from 5.2% under nitrogen chain-based attribution to 14.7% under supply chain-based attribution (14.665 ± 0.004 percentage points under river-retention ±10% and ±0.007 percentage points under ±20%), while markets outside the basin account for a further 34.2% of terminal nitrogen delivery (34.205 ± 0.001 percentage points under river-retention ±10% and ±0.001 percentage points under ±20%; Supplementary Note 6).

### Insert after the hotspot attribution paragraph

Suggested sentence:

These hotspot attribution patterns were insensitive to hydrological propagation uncertainty: supply chain-based H1/H2 eutrophication and hypoxia attributions changed by only ±0.074-0.075% under river-retention ±10% and ±0.149% under ±20%, with Nanning remaining the largest demand-linked contributor and the top-ten city set unchanged in every scenario (Supplementary Note 6).

## B. How to shift the Results style toward source-apportionment language

The current Results sometimes reads as economic accounting: "MRIO reallocates responsibility", "supply chain-based attribution reveals demand structure", or "responsibility shifts to sectors." For a Science/Nature-style source-apportionment framing, the unit of narration should be the ecological burden, not the accounting method. A useful template is:

For every 100 units of [eutrophication burden / hypoxia deficit], x units are attributable to [city / region / sector] through [direct nitrogen-chain source / demand-induced production source].

This makes the result read more like air-pollution source apportionment: receptor burden first, source contribution second, mechanism third.

### Replace method-led wording with burden-led wording

Less effective:

Supply chain-based attribution reveals that Guangzhou contributes 4.6% of the estuarine eutrophication burden and Shenzhen contributes 4.1%.

Recommended:

Of every 100 units of estuarine eutrophication burden, 4.6 units are attributable to production induced by Guangzhou final demand and 4.1 units to production induced by Shenzhen final demand. These are not local discharge signals; they are demand-linked source contributions routed through inland production and the river network.

Less effective:

Under supply chain-based attribution, the agricultural share falls to 33.3%, while food processing, construction and services contribute 19.9%, 17.9% and 17.1%.

Recommended:

For every 100 units of attributed coastal burden, direct nitrogen-chain apportionment assigns about 55 units to agricultural nitrogen sources. After tracing production to final demand, about 33 units remain linked to agricultural demand, while food processing, construction and services account for about 20, 18 and 17 units, respectively. The result indicates that part of the agricultural nitrogen reaching the estuary is ultimately maintained by downstream food, infrastructure and service demand.

Less effective:

Supply chain-based attribution redistributes upstream responsibility to distant consumption.

Recommended:

The receptor burden remains physically generated upstream, but its inducing sources are distributed across consuming regions. In the supply-chain apportionment, 43 of every 100 upstream-linked impact units are induced by demand outside the upstream region.

## C. Suggested rewrite for the Figure 2 Results paragraph

Source-apportionment version:

River-borne nitrogen produces two distinct coastal receptors: surface eutrophication and bottom hypoxia. Direct nitrogen-chain apportionment assigns 66.2 of every 100 units of eutrophication burden and 66.5 of every 100 units of hypoxia deficit to upstream sources. Agricultural cities such as Baise, Hechi and Nanning together account for about 24 units of every 100 units of coastal burden, identifying inland agricultural discharge as the dominant proximate source pathway. When the same receptor burden is traced to the final demand inducing production, the contribution field becomes more distributed. Guangzhou final demand accounts for about 4.6 units of every 100 units of eutrophication and hypoxia burden, and Shenzhen accounts for about 4.1 units. These contributions do not indicate dominant local discharge from Guangzhou or Shenzhen; they quantify demand-induced nitrogen generation in inland production systems that is transported downstream to the estuary.

## D. Suggested rewrite for the Figure 3 hotspot paragraph

Source-apportionment version:

The persistent hotspot cores concentrate the same source-receptor mechanism. In the severe eutrophication and hypoxia hotspots, direct nitrogen-chain apportionment identifies upstream agricultural sources as the dominant proximate contributors. In per-100-unit terms, agriculture contributes about 55 units of hotspot burden under direct source apportionment. After tracing production to final demand, about 33 units remain linked to agricultural demand, while food processing, construction and services contribute about 20, 18 and 17 units, respectively. Thus the hotspot burden is not only an upstream agricultural source problem; it is a receptor burden sustained by a portfolio of demand-induced production sources distributed across the basin and beyond it.

## E. Vocabulary changes

Use more:

- attributable burden
- source contribution
- receptor burden
- demand-induced source
- proximate nitrogen source
- contribution per 100 units of hypoxia deficit
- source-receptor pathway

Use less:

- economic responsibility
- MRIO responsibility
- reallocates responsibility
- consumption responsibility
- traditional production versus consumption accounting

The goal is not to remove the supply-chain method, but to make the Results read as ecological source apportionment rather than as an MRIO accounting result.
"""


def write_md() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    NOTE_MD.write_text(NOTE_TEXT, encoding="utf-8")
    MAIN_MD.write_text(MAIN_TEXT, encoding="utf-8")


def note_docx() -> None:
    doc = Document()
    style_doc(doc)
    add_title(doc, "Supplementary Note 6. Hydrological propagation matrix uncertainty")
    sections = NOTE_TEXT.split("\n## ")
    # skip top markdown title
    for block in sections[1:]:
        heading, _, body = block.partition("\n\n")
        doc.add_heading(heading.strip(), level=2)
        for para in body.strip().split("\n\n"):
            para = para.strip()
            if not para:
                continue
            if para.startswith("T_i") or para.startswith("r_i") or para.startswith("tau_ij"):
                p = doc.add_paragraph()
                run = p.add_run(para)
                run.font.name = "Consolas"
                run.font.size = Pt(10)
            else:
                doc.add_paragraph(para)

    doc.add_heading("Summary of numerical robustness", level=2)
    add_table(
        doc,
        ["Quantity", "Baseline", "Retention ±10%", "Retention ±20%"],
        [
            [
                "Terminal N delivery, nitrogen chain-based",
                "793.875 Gg N yr-1",
                "793.875 ± 0.579 Gg; ±0.073%",
                "793.875 ± 1.157 Gg; ±0.146%",
            ],
            [
                "Terminal N delivery, supply chain-based",
                "572.474 Gg N yr-1",
                "572.475 ± 0.434 Gg; ±0.076%",
                "572.475 ± 0.867 Gg; ±0.151%",
            ],
            [
                "Supply-chain GBA Core share",
                "14.665%",
                "±0.004 percentage points",
                "±0.007 percentage points",
            ],
            [
                "Supply-chain outside-PRB share",
                "34.205%",
                "±0.001 percentage points",
                "±0.001 percentage points",
            ],
            [
                "Top city ranking",
                "Baise (source); Nanning (demand)",
                "unchanged; top-ten overlap 10/10",
                "unchanged; top-ten overlap 10/10",
            ],
        ],
    )
    doc.save(NOTE_DOCX)


def main_docx() -> None:
    doc = Document()
    style_doc(doc)
    add_title(
        doc,
        "Results uncertainty insertions and source-apportionment revision suggestions",
        "Prepared from the U2 retention-scaled hydrological propagation matrix sensitivity results.",
    )
    for block in MAIN_TEXT.split("\n## ")[1:]:
        heading, _, body = block.partition("\n\n")
        doc.add_heading(heading.strip(), level=2)
        for part in body.strip().split("\n\n"):
            part = part.strip()
            if not part:
                continue
            if part.startswith("### "):
                doc.add_heading(part[4:].strip(), level=3)
            elif part in ["Current sentence:", "Suggested replacement:", "Suggested sentence:", "Less effective:", "Recommended:", "Use more:", "Use less:", "Source-apportionment version:"]:
                p = doc.add_paragraph()
                run = p.add_run(part)
                run.bold = True
            elif part.startswith("- "):
                for item in part.split("\n"):
                    doc.add_paragraph(item[2:].strip(), style=None)
            else:
                doc.add_paragraph(part)
    doc.save(MAIN_DOCX)


if __name__ == "__main__":
    write_md()
    note_docx()
    main_docx()
    print(NOTE_DOCX)
    print(MAIN_DOCX)
