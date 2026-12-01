"""
Text for altitudes, speeds and distances

Rounded, so that they're readable, and don't change all the time.
"""

SYSTEMS = ["aviation", "metric"]


def altitude(feet, system="aviation") -> str:
    if feet is None:
        return ""
    if system == "metric":
        return f"{round(feet * 0.3048 / 50) * 50} m"
    return f"{round(feet / 100) * 100} ft"


def speed(knots, system="aviation") -> str:
    if knots is None:
        return ""
    if system == "metric":
        return f"{round(knots * 1.852 / 10) * 10} km/h"
    return f"{round(knots / 5) * 5} kt"


def distance(km) -> str:
    return f"{km:.1f} km" if km < 9.95 else f"{km:.0f} km"
