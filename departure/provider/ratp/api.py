import os

from zeep import Client

WSDL_FILENAME = "data/Wsiv.wsdl"


def soap_client():
    return Client(wsdl=os.path.join(os.path.dirname(__file__), WSDL_FILENAME))


def soap_service():
    # create SOAP client
    client = soap_client()

    # if RATP_PROXY_SERVER is set, go through proxy server with authorised IP address
    if 'RATP_PROXY_SERVER' in os.environ:
        service = client.create_service(
            "{http://wsiv.ratp.fr}WsivSOAP11Binding",
            f"{os.environ['RATP_PROXY_SERVER']}/wsiv/services/Wsiv")

        return service
    
    # otherwise connect to RATP server directly
    return client.service


def get_lines_realtime_realm():
    # may fail with requests.exceptions.ConnectionError
    return soap_service().getLines(line={"realm": "r"})


def get_lines_by_code(code_query):
    return soap_service().getLines(
        line={"code": f"*{code_query}*", "realm": "r"}
    )


def get_directions(line_id):
    return soap_service().getDirections(line={"id": line_id})


def get_stations_by_line(line_id):
    return soap_service().getStations(station={"line": {"id": line_id}}).stations


def get_stations_by_name(name_query):
    return soap_service().getStations(
        station={"name": name_query, "line": {"realm": "r"}}
    )


def get_missions_next(line_id, station_id, direction_sens):
    return soap_service().getMissionsNext(
        station={"line": {"id": line_id}, "id": station_id},
        direction={"sens": direction_sens},
    )
