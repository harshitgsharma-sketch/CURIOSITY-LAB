"""Who is at home? City → the cricket team whose home it is, plus IPL franchise home cities.

Cricsheet gives a match's city and venue but no country, so this table maps every city that
appears in the men's international data to the "host" team (England covers Wales; Ireland covers
Northern Ireland; the Caribbean islands host West Indies). Cities whose host can't be told from the
city alone are resolved by venue. Unknown cities are left unmapped and reported as coverage.
"""

_BY_HOST = {
    "Australia": "Adelaide Brisbane Cairns Canberra Carrara Darwin Geelong Hobart Mackay Melbourne Perth Sydney Townsville",
    "Bangladesh": "Bogra Chattogram Chittagong Dhaka Fatullah Khulna Mirpur Sylhet",
    "England": "Birmingham Bristol Canterbury Cardiff Chelmsford Chester-le-Street Leeds London Manchester Nottingham Southampton Taunton",
    "India": "Ahmedabad Bangalore Bengaluru Chandigarh Chennai Cuttack Delhi Dharamsala Dharmasala Faridabad Guwahati Gwalior Hyderabad "
             "Indore Jaipur Jamshedpur Kanpur Kochi Kolkata Lucknow Margao Mohali Mumbai Nagpur New_Chandigarh Pune Raipur Rajkot Ranchi "
             "Thiruvananthapuram Vadodara Visakhapatnam Navi_Mumbai",
    "New Zealand": "Auckland Christchurch Dunedin Hamilton Lincoln Mount_Maunganui Napier Nelson Queenstown Wellington Whangarei",
    "Pakistan": "Faisalabad Karachi Lahore Multan Peshawar Rawalpindi Sind Sheikhupura",
    "South Africa": "Benoni Bloemfontein Cape_Town Centurion Durban East_London Gqeberha Johannesburg Kimberley Paarl Pietermaritzburg "
                    "Port_Elizabeth Potchefstroom",
    "Sri Lanka": "Colombo Dambulla Galle Hambantota Kandy Pallekele",
    "West Indies": "Antigua Barbados Basseterre Bridgetown Coolidge Dominica Grenada Gros_Islet Guyana Jamaica Kingston Kingstown North_Sound "
                   "Port_of_Spain Providence Roseau St_George's St_John's St_Kitts St_Lucia St_Vincent Tarouba Trinidad",
    "Zimbabwe": "Bulawayo Harare",
    "Ireland": "Belfast Bready Derry Dublin Londonderry",
    "Scotland": "Aberdeen Ayr Dundee Edinburgh Glasgow",
    "Netherlands": "Amstelveen Deventer Rotterdam The_Hague Utrecht",
    "United Arab Emirates": "Abu_Dhabi Dubai Sharjah",
    "Oman": "Al_Amarat",
    "Nepal": "Kathmandu Kirtipur",
    "Kenya": "Nairobi Mombasa",
    "Namibia": "Windhoek",
    "Uganda": "Entebbe Jinja Kampala",
    "United States of America": "Dallas Houston Lauderhill New_York Pearland",
    "Canada": "King_City Toronto",
    "Hong Kong": "Hong_Kong Mong_Kok",
    "Malaysia": "Bangi Kuala_Lumpur",
    "Papua New Guinea": "Port_Moresby",
    "Singapore": "Singapore",
    "Thailand": "Bangkok",
    "Indonesia": "Bali",
    "Qatar": "Doha",
    "Rwanda": "Kigali_City",
    "Nigeria": "Abuja Lagos",
    "Ghana": "Accra",
    "Botswana": "Gaborone",
    "Malawi": "Blantyre",
    "Tanzania": "Dar-es-Salaam",
    "Eswatini": "Malkerns",
    "Samoa": "Apia",
    "Vanuatu": "Port_Vila",
    "Panama": "Panama_City",
    "Argentina": "Buenos_Aires",
    "Brazil": "Seropedica",
    "Mexico": "Naucalpan",
    "Costa Rica": "Guacima",
    "Bhutan": "Gelephu",
    "Japan": "Sano Nisshin",
    "Denmark": "Brondby Copenhagen Ishoj Koge",
    "Finland": "Kerava Vantaa",
    "Sweden": "Stockholm",
    "Norway": "Oslo",
    "Estonia": "Tallinn",
    "Germany": "Krefeld",
    "Belgium": "Ghent Waterloo Zemst",
    "Luxembourg": "Walferdange",
    "France": "Dreux",
    "Spain": "Almeria Murcia",
    "Portugal": "Albergaria",
    "Italy": "Rome Spinaceto",
    "Austria": "Graz Latschach",
    "Hungary": "Szodliget",
    "Czech Republic": "Prague",
    "Romania": "Ilfov_County",
    "Bulgaria": "Sofia",
    "Serbia": "Belgrade",
    "Croatia": "Zagreb",
    "Malta": "Marsa",
    "Cyprus": "Episkopi",
    "Gibraltar": "Gibraltar",
    "Guernsey": "Castel Port__Soif Port_Soif St_Peter_Port",
    "Jersey": "St_Saviour",
    "Falkland Islands": "Stanley",
    "China": "",       # Hangzhou hosted the Asian Games: neutral for everyone (China played elsewhere)
    "South Korea": "",  # Incheon likewise
}
CITY_HOST = {c.replace("__", "  ").replace("_", " "): host for host, cities in _BY_HOST.items() for c in cities.split()}

# Cities shared by two cricket countries: decide by venue words.
AMBIGUOUS = {
    "Hamilton": [("Bermuda", "Bermuda"), ("Seddon", "New Zealand")],
    "George Town": [("Cayman", "Cayman Islands"), ("Guyana", "West Indies"), ("Bourda", "West Indies")],
    "Victoria": [("Geelong", "Australia"), ("Seychelles", "Seychelles"), ("Malta", "Malta"), ("Canada", "Canada"), ("Royal Athletic", "Canada")],
    "Hyderabad": [("Niaz", "Pakistan"), ("Sind", "Pakistan")],
    "St George's": [("Buenos Aires", "Argentina"), ("College", "Argentina")],
    "Kingston": [("Sabina", "West Indies")],
}
# Same team, different names over the years (so home cities and season records join up).
TEAM_ALIASES = {
    "Swaziland": "Eswatini",
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
}
IPL_HOME = {
    "Chennai Super Kings": {"Chennai"},
    "Mumbai Indians": {"Mumbai"},
    "Kolkata Knight Riders": {"Kolkata"},
    "Royal Challengers Bengaluru": {"Bangalore", "Bengaluru"},
    "Delhi Capitals": {"Delhi"},
    "Punjab Kings": {"Chandigarh", "Mohali", "New Chandigarh", "Dharamsala"},
    "Rajasthan Royals": {"Jaipur", "Guwahati"},
    "Sunrisers Hyderabad": {"Hyderabad"},
    "Deccan Chargers": {"Hyderabad"},
    "Gujarat Titans": {"Ahmedabad"},
    "Gujarat Lions": {"Rajkot"},
    "Lucknow Super Giants": {"Lucknow"},
    "Kochi Tuskers Kerala": {"Kochi"},
    "Pune Warriors": {"Pune"},
    "Rising Pune Supergiant": {"Pune"},
}
# IPL seasons played largely away from home grounds: every match there is treated as neutral.
IPL_NEUTRAL_SEASONS = {2009: "played in South Africa", 2020: "played in the UAE", 2021: "split India/UAE in bubbles",
                       2022: "played only in Mumbai, Pune and Ahmedabad"}


def team(name):
    return TEAM_ALIASES.get(name, name)


def city_from_venue(venue):
    if not venue:
        return None
    for c in sorted(CITY_HOST, key=len, reverse=True):
        if c.lower() in venue.lower():
            return c
    return venue.split(",")[-1].strip() if "," in venue else None


def host_of(city, venue):
    """Host team for an international match, or None if the city isn't known."""
    venue = venue or ""
    if city in AMBIGUOUS:
        for word, host in AMBIGUOUS[city]:
            if word.lower() in venue.lower():
                return host
        if city == "Hamilton":
            return "New Zealand"
        if city == "Kingston":
            return "West Indies"
        if city == "Hyderabad":
            return "India"
        if city == "St George's":
            return "West Indies"
        return None
    if city == "Coolidge":
        return "West Indies"  # Antigua
    if city in ("Hangzhou", "Incheon", "Bogota"):
        return "(neutral)"
    return CITY_HOST.get(city)


def home_side(row):
    """'team1', 'team2', 'neutral' or None (unknown) for a match row (needs city, venue, comp, teams)."""
    if row["comp"] == "IPL":
        if row["year"] in IPL_NEUTRAL_SEASONS:
            return "neutral"
        t1, t2 = team(row["team1"]), team(row["team2"])
        c = row["city"]
        h1, h2 = c in IPL_HOME.get(t1, ()), c in IPL_HOME.get(t2, ())
        if h1 and not h2:
            return "team1"
        if h2 and not h1:
            return "team2"
        return "neutral"
    h = host_of(row["city"], row["venue"])
    if h is None:
        return None
    if h == row["team1"]:
        return "team1"
    if h == row["team2"]:
        return "team2"
    return "neutral"
