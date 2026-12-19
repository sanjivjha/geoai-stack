# geoai-companion

Companion code for *The GeoAI Stack: From Pixels to Agents — open, cloud-portable geospatial AI for cities, climate, and infrastructure* by Sanjiv Kumar Jha.

Each chapter has one notebook. Every code listing, number, map, and data chart in the book comes from these notebooks, so you can reproduce each result on your own machine. Every pattern runs on open-source tools; cloud services are optional deployment targets.

The running case study is a climate-resilience platform for **Chennai**, India, built only on public data. The platform is the book's teaching example; it is not used or endorsed by any city, state, or port authority.

## Setup

The environment is managed with [uv](https://docs.astral.sh/uv/) and pinned in `uv.lock`.

```bash
uv sync                                      # create .venv with the locked versions
uv run python data/download_boundary.py      # Greater Chennai Corporation boundary (OpenStreetMap)
uv run python data/download_overture.py      # Overture Maps buildings for the Chennai AOI (~130 MB)
uv run python data/download_sentinel2.py     # one Sentinel-2 scene, clipped to the AOI
uv run jupyter lab
```

## Layout

| Path | Contents |
|---|---|
| `notebooks/` | One notebook per chapter, `chNN_<slug>.ipynb` |
| `src/geoai_stack/` | Shared code the notebooks import: config, data loaders, and per-chapter functions |
| `data/` | Download scripts only. Data lands in `data/raw/`, which git ignores |
| `config/city.yaml` | Chennai: area of interest and city values, each with a source |
| `config/economics.yaml` | Prices and costs (cloud, GPU, imagery), each with a source and date or an "illustrative" label |
| `config/regulations.yaml` | Policy and licensing parameters (India's geospatial guidelines, DPDP Act, data and model licenses) with source and effective date |
| `references/works-cited.md` | The full list of works cited in the book, kept online so it can be corrected without a reprint |

## Notebooks

| Chapter | Notebook | Data |
|---|---|---|
| 1 | `notebooks/ch01_why_where.ipynb` | OpenStreetMap boundary (relation 1766358); Overture Maps buildings (release 2026-11-18.0); Sentinel-2 L2A scene S2B_44PMV_20250213_0_L2A |

## Data sources and attribution

OpenStreetMap: © OpenStreetMap contributors, available under the Open Database License (ODbL), https://www.openstreetmap.org/copyright. Accessed through the Nominatim API under its usage policy.

Overture Maps Foundation, buildings theme, https://overturemaps.org. The theme combines OpenStreetMap, Google Open Buildings, and Microsoft ML Buildings, released under ODbL; each feature's `sources` column names its dataset and license.

Copernicus Sentinel-2 data (ESA), Level-2A, from the Sentinel-2 L2A Cloud Optimized GeoTIFFs open data collection, found through the Earth Search STAC API (Element 84). Contains modified Copernicus Sentinel data.

## Continuous integration

`.github/workflows/notebooks.yml` runs every `data/download_*.py` script and executes every notebook on each push.
