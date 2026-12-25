# Diseases for the newer plants (model v0.5)

Counts were read from each dataset's own files or page on 2026-12-24. Nothing here has been trained yet.

## What each plant can name

| Plant | Before | Now | Photos behind the new diseases |
| --- | --- | --- | --- |
| Soybean | bacterial blight, cercospora, downy mildew, frogeye | + rust, septoria brown spot, mosaic virus, sudden death syndrome | rust 951, brown spot 268, mosaic 707, sudden death 105 ([MH-SoyaHealthVision](https://data.mendeley.com/datasets/hkbgh5s3b7/1), [soybean leaf set](https://data.mendeley.com/datasets/6fhphxg297/2)) |
| Snake plant | symptoms only | own head: healthy, anthracnose, leaf withering | 89, 81, 86 ([indoor plants](https://data.mendeley.com/datasets/7wbstnfpjy/2)) |
| Aloe (new, split out of succulent) | symptoms only | own head: healthy, rust, anthracnose, leaf spot, rot | 1,410, 1,079, 500, 500, 838 ([set 1](https://data.mendeley.com/datasets/7w6t4zx33n/1), [set 2](https://data.mendeley.com/datasets/cksmdjw8gy/2)) |
| Wheat | stripe rust, leaf rust, septoria, powdery mildew | no change | |
| Barley | net blotch, scald | no change | The one extra set found is flatbed scans of brown rust and ramularia ([4ny92p2r8f](https://data.mendeley.com/datasets/4ny92p2r8f/1)), not photos |
| Canola | symptoms only | no change yet | Two INRAE sets of field leaves with one named disease each ([OKUEDY](https://doi.org/10.57745/OKUEDY), [R3HZOQ](https://doi.org/10.57745/R3HZOQ)). The site is closed until 2027-01-04, so classes and counts are unknown |
| Oats, money tree, rattlesnake plant, other succulents | symptoms only | no change | No labelled disease photos found |

Aloe is its own plant because every labelled succulent photo found is aloe. A "succulent" disease head trained on
them would name aloe diseases on jade or echeveria leaves it has never seen.

## Plants with no photos: diseases to collect

These stay on the general head, which names a symptom ("rust"), not a disease. A disease head needs photos of each
disease; aim for at least 150 per class, from many different plants, plus healthy leaves taken the same way.

| Plant | Diseases to collect | Source |
| --- | --- | --- |
| Oats | crown rust, stem rust, septoria leaf spot, barley yellow dwarf | [Prairie Oat Growers](https://poga.ca/production-resources/oat-growers-manual/disease-and-insect-management/) |
| Canola | blackleg, alternaria black spot, white rust, sclerotinia (stem) | [Alberta](https://alberta.ca/disease-of-oilseed-crops) |
| Rattlesnake plant (calathea family) | pseudomonas, alternaria and bipolaris leaf spots, cucumber mosaic virus | [APS](https://apsnet.org/edcenter/resources/commonnames/Pages/FoliagePlants.aspx) |
| Money tree | phytophthora leaf blight | [Plant Disease 2012](https://apsnet.org/publications/plantdisease/2012/September/Pages/96_9_1375.2.aspx) |

"Money plant" datasets are pothos, not money tree, so they stay in `other_plant`.

## Before training

1. **Do not merge this before v0.5 is trained.** The backend refuses a model whose class list differs from the app's, so
   v0.4 stops loading. Train from this branch, put v0.5 in `backend/models/`, then merge both.
2. The notebook already points at this branch and at v0.5. The new downloads are about 12 GB.
3. In cell 11, check the arrows for `aloeleaf`. Its folder names could not be read in advance. SunBurn must say `(skipped)`.
4. Re-run the dataset comparison. The loss is unchanged (λ 3, β 1, γ 2, missed-disease target 5%).

## How to read the scores

- Snake plant has about 13 test photos per class, so one photo moves recall by about 8 points.
- Soybean mosaic and brown spot, and aloe anthracnose, leaf spot and rot, each come from one dataset. The score shows
  how well the model does on that dataset, not on photos from an Ontario garden.
- Many soybean and aloe photos may be near-copies of each other, which makes test scores look better than they are.
- Soybean labels come from Indian fields. Soybean rust is unusual in Ontario, so treat a rust answer with care.
