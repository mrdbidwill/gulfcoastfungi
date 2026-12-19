# gulfcoastfungi

The code and public data of [gulfcoastfungi.com](https://gulfcoastfungi.com): Gulf Coast Fungi, a volunteer effort in
coastal areas of four U.S. Gulf states (Louisiana, Mississippi, Alabama and Florida) to get more mushroom specimens
DNA-sequenced (through MycoMap) and the results onto their public iNaturalist observations.

## Open to all

The code and the public data are here for anyone to use, copy or build on. The aim is more accurate fungal data, with
tools that help citizen scientists do careful work. Nothing here needs permission.

- **Code**: MIT License ([LICENSE](LICENSE)).
- **Data and page text**: Will Johnston's own data is dedicated to the public domain under CC0 1.0. Other people's
  material is listed with its own terms in [DATA_LICENSE.md](DATA_LICENSE.md).

## What is in it

One Django site: the public pages (home, data pages, iNaturalist search help), the events list,
the public specimen tracker (`/track/`), and the signed-in screens where volunteers manage events, specimens and plates.

| Folder | What |
|---|---|
| `config/` | Django settings and addresses |
| `pages/` | the public pages and the data pages (read from `data/*.csv`) |
| `accounts/`, `audit/`, `events/`, `tracking/` | sign-in and roles, the audit log, events, the sequencing tracker |
| `builds/` | the Tools section: tools by invited creators, with parts, steps, photos and versions (`/tools/`) |
| `data/` | iNaturalist counts behind the data pages, and the list of mushroom groups |
| `tools/` | the scripts that refresh `data/` from iNaturalist, all through one polite throttle |
| `deploy/` | how the site is run on its server |
| `docs/` | decisions, deploying, experiments, accessibility |

## Running it on your own computer

You need Docker. Then:

    docker compose up -d --build

and open http://localhost:8010/. Email the site sends lands in Mailpit at http://localhost:8035/.
Tests: `docker compose exec web python manage.py test` and `python3 -m unittest discover -s tools -t .`

## Project decisions

[docs/DECISIONS.md](docs/DECISIONS.md) records how the code is organized and why.
