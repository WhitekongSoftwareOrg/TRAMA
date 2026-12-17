import os
from dataclasses import replace
import unittest
from array import array
from base64 import b64decode
from unittest.mock import Mock, patch
import zlib

from PIL import Image
from textual.geometry import Region

from panel.dot_art import DotArt, Layout, cell_size, detect, dot_grid, encode, kitty, lattice, margins, sixel
from panel.scenery import SCENES, load_scene


class DotArtTests(unittest.TestCase):
    def test_grid_reads_complete_frames_and_preserves_spacing(self):
        meta = {"w": 2, "h": 1, "colors": [[0,0,0], [255,32,8]]}
        pixels = array('H', [0,1,1,0])
        self.assertEqual(dot_grid(meta,pixels,1,(6,3)).getpixel((0,0)), (255,32,8))
        mask = lattice(7,5)
        for x in range(7):
            for y in range(5):
                self.assertEqual(mask.getpixel((x,y)), 255 if x%3 < 2 and y%3 < 2 else 0)

    def test_sixel_clipped_last_band(self):
        tile = Image.new("RGB",(2,3),"white")
        data = sixel(tile,5,7,"#001122")
        self.assertIn('"1;1;5;7',data)
        self.assertIn('BB?BB',data)
        self.assertIn('WW?WW',data)
        self.assertEqual(data.count('-'),1)
        self.assertTrue(data.endswith('@@?@@\x1b\\'))

    def test_native_tiles_do_not_cover_controls(self):
        area = Region(0,4,163,38)
        for card in (Region(39,7,84,32),Region(0,4,80,38),area):
            parts = margins(area,card)
            self.assertEqual(sum(r.area for r in parts),area.area-card.area)
            for part in parts:
                self.assertTrue(area.contains_region(part))
                self.assertFalse(part.overlaps(card))
            layout = Layout(area,card,(7,14),'#011627')
            for protocol, header in [('sixel','\x1bP'),('kitty','a=T')]:
                self.assertEqual(encode(protocol,21,layout,*load_scene(SCENES[0]),2).count(header),
                                 len(parts))
                framed = replace(layout, outline='#365A7C')
                self.assertEqual(encode(protocol,21,framed,*load_scene(SCENES[0]),2).count(header),
                                 len(parts)+4)

    def test_kitty_chunking_and_cleanup(self):
        tile = Image.frombytes('RGB',(90,90),os.urandom(90*90*3))
        data = kitty(tile,42)
        chunks = [chunk.split(';')[1] for chunk in data.split('\x1b\\') if chunk]
        self.assertGreater(len(chunks),1)
        self.assertLessEqual(max(map(len,chunks)),4096)
        self.assertEqual(zlib.decompress(b64decode(''.join(chunks))),tile.tobytes())
        art = DotArt('kitty')
        self.addCleanup(art.close)
        layout = Layout(Region(0,4,83,27),Region(8,5,67,25),(8,16),'#011627')
        driver = Mock()
        art.prepare(layout,SCENES[0],1,*load_scene(SCENES[0]))
        art.next.result(timeout=3)
        self.assertTrue(art.advance(layout,SCENES[0],1))
        art.paint(driver,layout,True)
        self.assertIn('a=T',driver.write.call_args.args[0])
        art.paint(driver,None,True)
        self.assertIn(f'd=I,i={art.first_id}',driver.write.call_args.args[0])
        self.assertFalse(art.placed)

    @patch('panel.dot_art.window_size',return_value=(40,150,1500,880))
    def test_resize_and_text_fallback(self, window):
        self.assertEqual(cell_size((150,40)), (10,22))
        self.assertIsNone(cell_size((151,40)))
        with patch.dict(os.environ,TRAMA_ART='text'):
            self.assertIsNone(detect())
