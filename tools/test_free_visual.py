from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import free_visual as free

DRAWING = '<g fill="#c9ff59"><circle cx="128" cy="128" r="70"/><path d="M128 58Q140 25 160 37" stroke="#f4f4e8" fill="none" stroke-width="5"/></g>'


class FreeVisualTests(unittest.TestCase):
    def test_canvas_is_centered_and_only_safe_geometry_survives(self):
        result = free.normalize_drawing(DRAWING)
        root = ET.fromstring(result)
        self.assertEqual(root.get('transform'), 'translate(-128 -128)')
        with self.assertRaises(free.VisualUnavailable):
            free.normalize_drawing('<g><image href="https://example.com"/></g>')

    def test_full_svg_and_simple_black_white_aliases_are_normalized(self):
        root = ET.fromstring(free.normalize_drawing('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256"><circle cx="128" cy="128" r="40" fill="white"/></svg>'))
        self.assertEqual(root.find('.//circle').get('fill'), '#f4f4e8')

    def test_art_is_reused_only_for_the_same_bio(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(free, 'CACHE_FILE', Path(directory) / 'bio-art.json'):
                self.assertIsNone(free.cached_visual('apple'))
                visual = ('Apple', free.normalize_drawing(DRAWING))
                free.save_visual('apple', visual)
                self.assertEqual(free.cached_visual('apple'), visual)
                self.assertIsNone(free.cached_visual('Enjoy learning'))

    def test_emoji_entry_recovers_from_multiple_emojis_and_skintones(self):
        sample_catalog = [
            {'emoji': '🐛', 'hexcode': '1F41B', 'annotation': 'bug', 'tags': 'insect', 'openmoji_tags': '', 'skintone': ''},
            {'emoji': '👋', 'hexcode': '1F44B', 'annotation': 'waving hand', 'tags': 'wave', 'openmoji_tags': '', 'skintone': ''},
            {'emoji': '✨', 'hexcode': '2728', 'annotation': 'sparkles', 'tags': 'magic', 'openmoji_tags': '', 'skintone': ''},
        ]
        with patch.object(free, 'catalog', return_value=sample_catalog):
            self.assertEqual(free.emoji_entry('🐛🐞')['hexcode'], '1F41B')
            self.assertEqual(free.emoji_entry('👋🏽')['hexcode'], '1F44B')

    def test_generate_visual_falls_back_when_model_fails_or_outputs_invalid_json(self):
        sample_catalog = [
            {'emoji': '🐛', 'hexcode': '1F41B', 'annotation': 'bug', 'tags': 'animal, insect', 'openmoji_tags': '', 'skintone': ''},
            {'emoji': '✨', 'hexcode': '2728', 'annotation': 'sparkles', 'tags': 'magic', 'openmoji_tags': '', 'skintone': ''},
        ]
        class BrokenModel:
            def create_chat_completion(self, **_kwargs):
                return {'choices': [{'message': {'content': '{"subject": "bugs", "emoji": "bug"}'}}]}

        with patch.object(free, 'catalog', return_value=sample_catalog), \
             patch.object(free, 'icon_geometry', return_value='<g><circle cx="36" cy="36" r="10" fill="#c9ff59"/></g>'):
            with patch.object(free, 'load_model', return_value=BrokenModel()):
                subject, drawing = free.generate_visual('Enjoy bugs!!!')
                self.assertIn('Enjoy bugs', subject)
                ET.fromstring(drawing)
            with patch.object(free, 'load_model', side_effect=ImportError('no llama_cpp')):
                subject, drawing = free.generate_visual('Enjoy bugs!!!')
                self.assertIn('Enjoy bugs', subject)
                ET.fromstring(drawing)

    def test_keyword_visual_returns_safe_svg_when_catalog_is_unreachable(self):
        with patch.object(free, 'catalog', side_effect=OSError('network down')):
            subject, drawing = free.keyword_visual('Enjoy bugs!!!')
            self.assertEqual(subject, 'Enjoy bugs!!!')
            ET.fromstring(drawing)


if __name__ == '__main__':
    unittest.main()
