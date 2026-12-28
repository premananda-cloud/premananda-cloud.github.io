# Brand Specification: Typography & Color Palettes

**Core Values:** Pragmatism · Rigor · Principled · Precise · Realist · Strict  
**Design Filters:** Timeless · Professional · Quality · Restraint · One Crafted Detail

---

## 1. Locked Typography (Open-Source)

* **Primary / UI / Wordmark Option A:** `IBM Plex Sans`
  * *Wordmark usage:* SemiBold (600) or Medium (500), ALL CAPS, tracking `+80` to `+100`
  * *Body / UI usage:* Regular (400) and Medium (500), natural tracking
* **Wordmark Option B (If paired with a minimal geometric mark):** `IBM Plex Serif` (or `Libre Baskerville`)
  * *Usage:* Regular (400) or Medium (500), Title Case
* **Technical Accent / Metadata (Optional):** `IBM Plex Mono`
  * *Usage:* Regular (400), for small labels, version stamps, or grid/datum coordinates

---

## 2. Color Palettes (To Test Across Concepts)

**Application Rule:** Maintain an `85 / 10 / 5` split (Canvas / Primary Ink / Accent). The accent is reserved strictly for *one crafted detail* (e.g., keystone, plumb bob tip, or proof mark) and omitted in pure monochrome/small-scale tests.

### Option 1: Architectural / Steel-Ink (Graphite + Brass)
| Role | Name | Hex |
| :--- | :--- | :--- |
| **Primary (Ink)** | Deep Charcoal / Graphite | `#1C1F22` |
| **Canvas (Light)** | Warm Architectural Paper | `#F4F3EF` |
| **Accent (5%)** | Oxidized Brass / Bronze | `#9A7B4F` |

### Option 2: Classic Institutional (Matte Navy + Limestone)
| Role | Name | Hex |
| :--- | :--- | :--- |
| **Primary (Ink)** | Matte Midnight Navy | `#182230` |
| **Canvas (Light)** | Limestone Off-White | `#F5F5F2` |
| **Accent (5%)** | Muted Slate Blue / Warm Stone | `#5C6F82` / `#A69F95` |

### Option 3: Monolith / Signal (Obsidian + Iron Oxide Red)
| Role | Name | Hex |
| :--- | :--- | :--- |
| **Primary (Ink)** | Matte Obsidian | `#141414` |
| **Canvas (Light)** | Chalk / Ash White | `#F7F7F5` |
| **Secondary Neutral** | Concrete Gray | `#6E7175` |
| **Accent (5%)** | Vermilion / Iron Oxide Red | `#A63A2B` |

---

## 3. Inkscape Color Setup Notes
* Always build and test geometry in **Pure Black (`#000000`) on Pure White (`#FFFFFF`)** first (Step 6).
* Match the stroke weight of your monogram mark to the stem thickness of `IBM Plex Sans` at the intended lockup size.
* Avoid gradients or drop shadows across all three palettes.
