"""Physical constants and material erosion-yield data for VLEO AO budgets.

All quantities are SI unless the name says otherwise. Atomic-oxygen (AO)
erosion yields keep the conventional unit ``cm**3/atom`` (volume eroded per
incident oxygen atom), not SI ``m**3/atom``.
"""

from dataclasses import dataclass

# --- Earth and environment -------------------------------------------------
R_E = 6_371_000.0  # mean Earth radius [m]
mu_E = 3.986_004_418e14  # Earth gravitational parameter [m**3/s**2]
g_0 = 9.806_65  # standard gravity [m/s**2]

# --- Atomic oxygen ---------------------------------------------------------
N_A = 6.022_140_76e23  # Avogadro constant [1/mol]
m_O = 15.9994e-3 / N_A  # mass of one O atom [kg] (molar mass / N_A)


@dataclass(frozen=True)
class MaterialSpec:
    """AO erosion properties of one spacecraft coating material.

    Attributes:
        name: Human-readable material name.
        erosion_yield_cm3_atom: Volume eroded per incident O atom [cm**3/atom].
        default_thickness_um: Representative coating thickness [um].
        density_kg_m3: Bulk density [kg/m**3].
        notes: Source, estimate basis, or TODO.
    """

    name: str
    erosion_yield_cm3_atom: float
    default_thickness_um: float
    density_kg_m3: float
    notes: str = ""


# Erosion yields are literature-order placeholders: they are the right
# magnitude for ranking materials, NOT flight-qualified values.
# TODO: replace each yield with a cited ASTM E2089 / NASA AO database value.
MATERIALS: dict[str, MaterialSpec] = {
    "kapton_h": MaterialSpec(
        name="Kapton H polyimide",
        erosion_yield_cm3_atom=3.0e-24,  # classic AO reference material
        default_thickness_um=25.4,  # 1 mil film
        density_kg_m3=1420.0,
        notes="Placeholder. Source: TODO (NASA MSFC AO database).",
    ),
    "teflon_fep": MaterialSpec(
        name="Teflon FEP fluoropolymer",
        erosion_yield_cm3_atom=0.35e-24,
        default_thickness_um=25.4,  # 1 mil film
        density_kg_m3=2150.0,
        notes="Placeholder. Source: TODO (NASA MSFC AO database).",
    ),
    "sio2_coated_kapton": MaterialSpec(
        name="SiO2-coated Kapton H",
        erosion_yield_cm3_atom=0.01e-24,  # barrier-coating estimate
        default_thickness_um=25.4,  # Kapton substrate, coating on top
        density_kg_m3=1420.0,  # approximated by the Kapton substrate
        notes="Barrier-coating estimate; depends on coating integrity. Source: TODO.",
    ),
    "cnt_polymer_shield": MaterialSpec(
        name="CNT-polymer composite shield",
        erosion_yield_cm3_atom=0.5e-24,  # composite estimate
        default_thickness_um=50.0,
        density_kg_m3=1300.0,
        notes="Composite estimate; highly process dependent. Source: TODO.",
    ),
}
