
from typing import Any, Dict, List, Optional
import json
import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any, List, Optional


class SourceReferenceBuilder:
    """
    Build SourceReference metadata by matching each extracted field's
    original_text against the original ParsedDocument blocks.
    """

    def __init__(self, parsed_document: Any) -> None:
        self.document_id = parsed_document.document_id
        self.source_filename = parsed_document.source_filename
        self.blocks = parsed_document.blocks

    @staticmethod
    def _get_value(obj: Any, key: str, default: Any = None) -> Any:
        if isinstance(obj, dict):
            return obj.get(key, default)
        return getattr(obj, key, default)

    @staticmethod
    def _get_block_text(block: Any) -> str:
        for field in ("original_text", "text", "original_str"):
            value = SourceReferenceBuilder._get_value(block, field)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return ""

    def _normalize_text(self, text: str) -> str:
        """
        Normalize text to make comparison resilient to PDF formatting
        differences.
        """
        if not text:
            return ""

        text = unicodedata.normalize("NFKC", text)

        # Normalize different types of hyphens and dashes.
        text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)

        # Normalize whitespace, including newlines and tabs.
        text = re.sub(r"\s+", " ", text)

        return text.strip().casefold()
    

    def _find_matching_blocks(
        self,
        original_texts: Optional[List[str]],
    ) -> List[Any]:
        """
        Match extractor-provided original texts against parsed PDF blocks.

        Matching priority:
            1. Normalized exact match
            2. Normalized containment
            3. Matching across consecutive PDF blocks
            4. High-confidence fuzzy match

        Returns the original ParsedDocument blocks, not reconstructed blocks.
        """
        if not original_texts or not self.blocks:
            return []

        matched_blocks = []
        seen_block_ids = set()

        # Cache normalized block text to avoid repeatedly normalizing.
        block_data = []

        for block in self.blocks:
            block_text = self._get_block_text(block)

            if not isinstance(block_text, str) or not block_text.strip():
                continue

            block_id = self._get_value(block, "block_id")

            if block_id is None:
                continue

            block_data.append({
                "block": block,
                "block_id": block_id,
                "text": block_text,
                "normalized": self._normalize_text(block_text),
            })

        def add_blocks(candidates):
            for candidate in candidates:
                block_id = candidate["block_id"]

                if block_id not in seen_block_ids:
                    seen_block_ids.add(block_id)
                    matched_blocks.append(candidate["block"])

        for original_text in original_texts:
            if not isinstance(original_text, str):
                continue

            original_text = original_text.strip()

            if not original_text:
                continue

            target = self._normalize_text(original_text)

            if not target:
                continue

            # -------------------------------------------------
            # 1. Normalized exact match
            # -------------------------------------------------
            exact_matches = [
                item
                for item in block_data
                if item["normalized"] == target
            ]

            if exact_matches:
                add_blocks(exact_matches)
                continue

            # -------------------------------------------------
            # 2. Normalized containment
            # -------------------------------------------------
            containment_matches = [
                item
                for item in block_data
                if target in item["normalized"]
            ]

            if containment_matches:
                # Prefer the smallest matching block(s).
                shortest_length = min(
                    len(item["normalized"])
                    for item in containment_matches
                )

                best_matches = [
                    item
                    for item in containment_matches
                    if len(item["normalized"]) == shortest_length
                ]

                add_blocks(best_matches)
                continue

            # -------------------------------------------------
            # 3. Match text spanning consecutive PDF blocks
            # -------------------------------------------------
            multi_block_matches = self._find_multi_block_matches(
                target=target,
                block_data=block_data,
            )

            if multi_block_matches:
                add_blocks(multi_block_matches)
                continue

            # -------------------------------------------------
            # 4. High-confidence fuzzy matching
            # -------------------------------------------------
            fuzzy_matches = self._find_fuzzy_matches(
                target=target,
                block_data=block_data,
            )

            if fuzzy_matches:
                add_blocks(fuzzy_matches)

        return matched_blocks

    def _find_multi_block_matches(
    self,
    target: str,
    block_data: List[dict],
    max_blocks: int = 5,
) -> List[dict]:
        """
        Attempt to match original text against consecutive PDF blocks.

        Useful when PDF parsing splits a sentence or paragraph
        across multiple blocks.
        """
        if not target:
            return []

        best_match = []
        best_score = 0.0

        for start_index in range(len(block_data)):
            combined_text = ""

            for end_index in range(
                start_index,
                min(start_index + max_blocks, len(block_data)),
            ):
                combined_text += " " + block_data[end_index]["normalized"]
                combined_text = combined_text.strip()

                if not combined_text:
                    continue

                # Normalized exact match across consecutive blocks.
                if combined_text == target:
                    return block_data[start_index:end_index + 1]

                # Containment: extracted text may be a portion of
                # the combined PDF text.
                if target in combined_text:
                    return block_data[start_index:end_index + 1]

                # Fuzzy score against the combined text.
                score = SequenceMatcher(
                    None,
                    target,
                    combined_text,
                ).ratio()

                if score > best_score:
                    best_score = score
                    best_match = block_data[start_index:end_index + 1]

        # Only accept high-confidence fuzzy matches.
        if best_score >= 0.90:
            return best_match

        return []
    
    def _find_fuzzy_matches(
    self,
    target: str,
    block_data: List[dict],
    threshold: float = 0.90,
) -> List[dict]:
        """
        Find a high-confidence approximate match against individual blocks.

        Does not return low-confidence candidates.
        """
        if not target:
            return []

        best_score = 0.0
        best_matches = []

        for item in block_data:
            score = SequenceMatcher(
                None,
                target,
                item["normalized"],
            ).ratio()

            if score > best_score:
                best_score = score
                best_matches = [item]

            elif score == best_score and score > 0:
                best_matches.append(item)

        if best_score >= threshold:
            return best_matches

        return []

    def _build_reference(self, block: Any) -> Dict[str, Any]:
        """Build source metadata from the authoritative parsed block."""
        reference = {
            "document_id": self.document_id,
            "block_id": self._get_value(block, "block_id"),
            "page_number": self._get_value(block, "page_number"),
            "original_text": self._get_block_text(block),
        }

        optional_fields = (
            "section",
            "subsection",
            "paragraph_index",
            "table_index",
            "row_index",
            "column_index",
        )

        for field in optional_fields:
            value = self._get_value(block, field)
            if value is not None:
                reference[field] = value

        return {
            key: value
            for key, value in reference.items()
            if value is not None
        }

    def build_field(self, extracted_field: Dict[str, Any]) -> Dict[str, Any]:
        """Attach source_references to one extracted field."""
        print("extracted field")
        print(extracted_field)
        if not isinstance(extracted_field, dict):
            return {
                "value": extracted_field,
                "source_references": [],
            }
        print('extracted_field is a dict')
        original_texts = extracted_field.get("original_text", [])
        

        if isinstance(original_texts, str):
            original_texts = [original_texts]
        print("original_texts")
        print(original_texts)

        matching_blocks = self._find_matching_blocks(original_texts)

        print("matching_blocks")
        print(matching_blocks)

        references = [
            self._build_reference(block)
            for block in matching_blocks
        ]

        result = {
            key: value
            for key, value in extracted_field.items()
        }

        print("result before adding source_references")
        print(result)

        result["source_references"] = references
        del result["original_text"]

        print("result after adding source_references")
        print(result)

        return result

    def build_entity(self, extracted_entity: Dict[str, Any]) -> Dict[str, Any]:
        """Attach source_references to every field in one extracted entity."""

        result = {}

        print("Building entity for extracted_entity:")
        print(extracted_entity)

        for field_name, field_data in extracted_entity.items():
            if (
                isinstance(field_data, dict)
                and ("value" in field_data or "original_text" in field_data)
            ):
                print("Building field for:", field_name)
                print("field_data:", field_data)
                result[field_name] = self.build_field(field_data)
            else:
                result[field_name] = field_data

        return result
    
    def build_contact_entity(self, extracted_entity: Dict[str, Any]) -> Dict[str, Any]:
        """Build source references for every extracted entity field."""
        entity_json = json.loads(extracted_entity)
        if not isinstance(entity_json, dict):
            raise ValueError("Extracted entity must be a dictionary.")

        return json.dumps(self.build_entity(entity_json))

    def build_profile_entity(self, extracted_entity: Dict[str, Any]) -> Dict[str, Any]:
            """Build source references for every extracted entity field."""
            entity_json = json.loads(extracted_entity)
            if not isinstance(entity_json, dict):
                raise ValueError("Extracted entity must be a dictionary.")

            entity_json = entity_json.get("profile", {})
    
            return json.dumps(self.build_entity(entity_json))

        

    def build_education_entity(self, extracted_entity: Dict[str, Any]) -> Dict[str, Any]:
        """Build source references for every extracted education entity field."""
        entity_json = json.loads(extracted_entity)
        if not isinstance(entity_json, dict):
            raise ValueError("Extracted entity must be a dictionary.")

        if isinstance(entity_json, dict) and "education" in entity_json:
            list_result = [
                self.build_entity(item)
                for item in entity_json['education']
            ]
            return json.dumps(list_result)
