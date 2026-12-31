"""Recognises a postal location ("city, state, country" in any combination). Shared by the parser,
which files it under ``contact.address``, and the validator, which flags one left elsewhere."""
import re

_COUNTRIES = """india|united states|united states of america|usa|u.s.a|us|united kingdom|uk|canada|australia|
germany|france|singapore|china|japan|netherlands|ireland|pakistan|bangladesh|nepal|sri lanka|uae|
united arab emirates|brazil|spain|italy|sweden|norway|denmark|finland|switzerland|austria|belgium|
poland|portugal|russia|ukraine|turkey|israel|saudi arabia|qatar|egypt|south africa|nigeria|kenya|mexico|
argentina|chile|colombia|new zealand|indonesia|malaysia|philippines|thailand|vietnam|south korea|korea|
republic of korea|s.korea|taiwan|hong kong"""
_STATES = """andhra pradesh|arunachal pradesh|assam|bihar|chhattisgarh|goa|gujarat|haryana|himachal pradesh|
jharkhand|karnataka|kerala|madhya pradesh|maharashtra|manipur|meghalaya|mizoram|nagaland|odisha|punjab|
rajasthan|sikkim|tamil nadu|telangana|tripura|uttar pradesh|uttarakhand|west bengal|delhi|new delhi|
jammu and kashmir|ladakh|puducherry|chandigarh|california|new york|texas|washington|massachusetts|
illinois|florida|georgia|virginia|colorado|oregon|pennsylvania|ohio|michigan|arizona|new jersey|
north carolina|ontario|british columbia|quebec|england|scotland|wales|new south wales|victoria|
queensland|bavaria"""
_CITIES = """bengaluru|bangalore|mumbai|pune|hyderabad|chennai|kolkata|gurgaon|gurugram|noida|ahmedabad|
jaipur|lucknow|kochi|coimbatore|salem|indore|nagpur|surat|bhopal|patna|mysuru|mysore|vizag|
visakhapatnam|thiruvananthapuram|nashik|san francisco|san jose|los angeles|seattle|boston|chicago|austin|
denver|atlanta|london|berlin|bremen|munich|paris|amsterdam|dublin|toronto|vancouver|sydney|melbourne|
singapore|dubai|tokyo|seoul|beijing|shanghai|palo alto|mountain view|new york city"""
# two-letter codes count only in capitals: "Albany, NY" is a place, "react, js" is not
_CODES = frozenset("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH "
                   "NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC ON BC QC".split())


def _names(block: str) -> frozenset:
    return frozenset(n.strip() for n in block.split("|") if n.strip())


class PlaceMatcher:
    REGIONS = _names(_COUNTRIES) | _names(_STATES)
    CITIES = _names(_CITIES)
    _AREA = re.compile(r"^(?:greater\s+[\w .-]+?(?:\s+(?:metropolitan\s+)?area)?|[\w .-]+?\s+(?:bay|metro|metropolitan)\s+area)$",
                       re.I)
    _NOT_A_PLACE = re.compile(r"@|://|www\.|\b(?:university|institute|college|school|engineer|developer)\b", re.I)

    def clean(self, text: str) -> str:
        """The location without a label and stray separators: "Address: Pune, India ," ."""
        return re.sub(r"^(?:address|location)\s*[:\-]\s*", "", text.strip(), flags=re.I).strip(" ,;|·•")

    def is_place(self, text: str) -> bool:
        line = self.clean(text)
        if not line or len(line.split()) > 8 or self._NOT_A_PLACE.search(line):
            return False
        if self._AREA.match(line):
            return True
        parts = [p.strip(" .") for p in re.sub(r"[-\s]*\b\d{5,6}\b", "", line).split(",") if p.strip(" .")]
        if not parts or len(parts) > 5:
            return False
        last = parts[-1]
        if len(parts) == 1:
            return last.casefold() in self.CITIES | self.REGIONS and last.casefold() != "us"
        return last.casefold() in self.REGIONS | self.CITIES or last in _CODES or parts[0].casefold() in self.CITIES
