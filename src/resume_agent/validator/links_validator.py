
from typing import Any, Dict, List


class ProfessionalLinksValidator:
    """Validate and normalize extracted professional links."""

    REQUIRED_LINK_FIELDS = {"platform", "url", "description"}

    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(data, dict):
            raise ValueError(
                "Professional links data must be a JSON object."
            )

        if set(data.keys()) != {"links"}:
            raise ValueError(
                "Expected exactly one field: 'links'."
            )

        links = data["links"]

        if not isinstance(links, list):
            raise ValueError("'links' must be a list.")

        validated_links: List[Dict[str, Any]] = []
        seen_urls = set()

        for index, link in enumerate(links):
            if not isinstance(link, dict):
                raise ValueError(
                    "Link at index {} must be a JSON object.".format(index)
                )

            if set(link.keys()) != self.REQUIRED_LINK_FIELDS:
                raise ValueError(
                    "Link at index {} must contain exactly: "
                    "platform, url, description.".format(index)
                )

            platform = link["platform"]
            url = link["url"]
            description = link["description"]

            # Skip links without a usable URL.
            if not isinstance(url, str) or not url.strip():
                continue

            if not isinstance(platform, str) or not platform.strip():
                raise ValueError(
                    "Link platform at index {} must be a non-empty string."
                    .format(index)
                )

            if description is not None and not isinstance(
                description, str
            ):
                raise ValueError(
                    "Link description at index {} must be a string or None."
                    .format(index)
                )

            platform = platform.strip()
            url = url.strip()
            description = (
                description.strip()
                if isinstance(description, str)
                else None
            )

            if description == "":
                description = None

            normalized_url = url.casefold().rstrip("/")

            if normalized_url in seen_urls:
                continue

            seen_urls.add(normalized_url)

            validated_links.append({
                "platform": platform,
                "url": url,
                "description": description,
            })

        data["links"] = validated_links
        return data
