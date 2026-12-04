import requests
from zeep import Client
from zeep import xsd
from zeep.exceptions import Error as ZeepError
from zeep.transports import Transport

from departure.commons import config

from . import commons

HEADER = xsd.Element(
    "{http://thalesgroup.com/RTTI/2013-11-28/Token/types}AccessToken",
    xsd.ComplexType(
        [
            xsd.Element(
                "{http://thalesgroup.com/RTTI/2013-11-28/Token/types}" "TokenValue",
                xsd.String(),
            ),
        ]
    ),
)

WSDL = "https://lite.realtime.nationalrail.co.uk/OpenLDBWS/wsdl.aspx?ver=2017-10-01"
TIMEOUT_IN_S = 15


def soap_client():
    commons.check_settings()

    return {
        "headers": [HEADER(TokenValue=config.get("national_rail.token"))],
        "client": Client(
            wsdl=WSDL,
            transport=Transport(timeout=TIMEOUT_IN_S, operation_timeout=TIMEOUT_IN_S),
        ),
    }


def get_departure_board_with_details(station_id: str, num_rows: int = 10):
    try:
        soap_client_dict = soap_client()

        return soap_client_dict["client"].service.GetDepBoardWithDetails(
            crs=station_id, numRows=num_rows, _soapheaders=soap_client_dict["headers"]
        )
    except (requests.exceptions.RequestException, ZeepError) as e:
        raise commons.NationalRailException(
            f"National Rail request failed: {str(e) or type(e).__name__}"
        ) from e
