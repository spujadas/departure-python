![Departure](https://raw.githubusercontent.com/spujadas/departure-python/master/docs/images/departure.png)

This Python package provides a CLI, a web API server, and a library to:

- get station information and departures from public transport operators,
- update a virtual or physical departure board with departure information for a station.

Departure has out-of-the-box support for the following operators:

- [London Underground](https://tfl.gov.uk/modes/tube/) (UK),
- [National Rail](https://www.nationalrail.co.uk/) (UK),
- [Nederlandse Spoorwegen](https://www.ns.nl/) (Netherlands),
- [Île-de-France Mobilités (IDFM)](https://www.iledefrance-mobilites.fr/) (France),
- [SNCF](https://www.sncf.com/) (France).

It can also display the flights near a location.

Departure information is sent to the [Go board server](https://github.com/spujadas/departure-board-server-go) over WebSocket (MessagePack wire format, see the [protocol](https://github.com/spujadas/departure-board-server-go/blob/master/PROTOCOL.md)), which composites and animates the content at 30 FPS on a virtual display or a physical LED matrix.

The image below shows the content of a board, as displayed by the Go board server.

![Virtual departure board - SNCF (FR) - Paris Montparnasse](https://raw.githubusercontent.com/spujadas/departure-python/master/docs/images/departure-server-sncf-paris-montparnasse.gif)

The video clip below was made using a physical LED matrix board on a Raspberry Pi.

![Departure board - National Rail (UK) - Victoria station](https://raw.githubusercontent.com/spujadas/departure-python/master/docs/images/departure-board-national-rail-victoria.gif)

The [official web front end](https://github.com/spujadas/departure-front-end) provides a human-friendly way to interact with the web API server.

![Departure web front end - SNCF Montparnasse](https://raw.githubusercontent.com/spujadas/departure-python/master/docs/images/departure-web-sncf-montparnasse.gif)



### About

Written by [Sébastien Pujadas](https://pujadas.net/), released under the [MIT license](https://github.com/spujadas/departure-python/blob/master/LICENSE).

All product names, logos, and brands are property of their respective owners. All company, product and service names used in this project are for identification purposes only. Use of these names, logos, and brands does not imply endorsement.

The London Underground (TfL Tube) engine is powered by TfL Open Data. Contains OS data © Crown copyright and database rights 2016' and Geomni UK Map data © and database rights [2019].

The National Rail engine is powered by [National Rail Enquiries](https://www.nationalrail.co.uk/). The built-in list of National Rail station codes was derived from https://www.nationalrail.co.uk/stations_destinations/48541.aspx.

The built-in list of Nederlandse Spoorwegen station codes was retrieved from [Rijden de Treinen](https://www.rijdendetreinen.nl/over/open-data).

The IDFM engine uses the open data published by [Île-de-France Mobilités](https://prim.iledefrance-mobilites.fr/).

The SNCF engine uses the [Réseau SNCF TGV, Intercités et TER](https://transport.data.gouv.fr/datasets/horaires-sncf) dataset published on transport.data.gouv.fr, which is released under the [ODbL (Open Database License)](https://opendatacommons.org/licenses/odbl/).

The flight engine uses aircraft positions from [adsb.fi](https://adsb.fi/) (for personal, non-commercial use), or from [adsb.lol](https://www.adsb.lol/) ([ODbL](https://opendatacommons.org/licenses/odbl/)) if it's down; routes and airlines from [adsbdb](https://www.adsbdb.com/) and [hexdb.io](https://hexdb.io/) (free for personal use that isn't public-facing); and locations of places © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), found using Nominatim ([usage policy](https://operations.osmfoundation.org/policies/nominatim/)). The flight route data in adsbdb is the work of David Taylor, Edinburgh and Jim Mason, Glasgow, and may not be copied, published, or incorporated into other databases without the explicit permission of David J Taylor, Edinburgh.
