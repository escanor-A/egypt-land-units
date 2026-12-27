# egypt-land-units

Read an Egyptian land area the way ads write it, and put a price on it per metre.

```bash
python land.py "2 فدان و12 قيراط و6 سهم" --price 10545830
```

```
2 فدان و12 قيراط و6 سهم
  2 feddan + 12 qirat + 6 sahm
  = 10,545.83 m2 = 1.055 hectare = 2.606 acre
  price 10,545,830.00 EGP: 1,000.00 EGP per m2, 4,200,828.55 EGP per feddan, 175,034.52 EGP per qirat
```

Going the other way:

```bash
python land.py --sqm 10500
```

```
  10,500.00 m2 = 1.050 hectare = 2.595 acre
  = 2 feddan, 11 qirat, 23 sahm, 5.22 m2 left over
```

## The problem

Land in Egypt is advertised in feddan, qirat and sahm: "فدان و١٢ قيراط", "٦ سهم", "2.5 فدان". Building plots are priced per square metre, farmland per feddan. To compare two offers, or to check that a price per feddan is not hiding a small plot, someone has to convert between the three units and the square metre by hand, and the units nest twice: 24 qirat in a feddan, and 24 sahm in a qirat.

## What it does

- Reads the notation people actually write: `2 فدان و12 قيراط و6 سهم`, `12 قيراط`, `2.5 feddan`, `3 feddan 12 qirat 6 sahm`, `6 سهم`, with Arabic-Indic or Latin digits. A unit with no number in front of it counts as one.
- Gives the area in square metres, hectares and acres.
- Splits square metres back into whole feddan, qirat and sahm, and says how many square metres are left over.
- Prices it: a total price gives the price per square metre, per feddan and per qirat; a price per feddan gives the total.
- Reads a CSV of plots with an area column and an optional price column.

## The numbers, and where they come from

| Relation | Value |
|---|---|
| 1 feddan | 24 qirat |
| 1 qirat | 24 sahm |
| 1 feddan | 4200.83 m² = 0.420 hectare = 1.038 acre |
| 1 qirat | 175.03 m² |
| 1 sahm | 7.29 m² |

Two sources, both read on 2026-12-27:

- `https://en.wikipedia.org/wiki/Feddan` gives 1 feddan = 24 kirat = 4200 m² = 0.420 hectares = 1.037 acres, and one kirat as 175 square metres.
- `https://ar.wikipedia.org/wiki/فدان` gives the finer split used here: the feddan as 4200.83 m², the qirat as 175.02 m² and the sahm as 7.29 m², with the qirat divided into 24 sahm.

The two pages round differently (4200 against 4200.83), so this tool takes 4200.83 m² as the feddan and derives the qirat and the sahm by dividing, which reproduces the Arabic page's 175.03 and 7.29. A test checks those relations, so the numbers cannot drift without a test failing.

## What it does not do

- It is arithmetic, not a survey. It does not check boundaries, registration or the cadastral record, and it does not decide what an official document will say.
- It only converts. It does not know local prices, and it does not judge whether an offer is fair.
- The feddan is not the same everywhere: the Syrian feddan is a vaguer quantity, and this tool is about the Egyptian one.

## Files

- `land.py` - the converter, standard library only.
- `test_land.py` - 23 tests, no network.
- `example-plots.csv` - three plots to try the CSV mode.

## Run the tests

```bash
python -m unittest -q test_land
```
