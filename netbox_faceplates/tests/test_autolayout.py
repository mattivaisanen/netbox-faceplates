"""Auto layout is a pure function: these run without any NetBox data."""
from django.test import SimpleTestCase

from netbox_faceplates.autolayout import Rect, Settings, auto_layout, place_label
from netbox_faceplates.connectors import EAR_WIDTH, FACE_WIDTH
from netbox_faceplates.ports import PortInfo


def ports(kind, port_type, names):
    return [PortInfo(kind=kind, name=name, type=port_type) for name in names]


class AutoLayoutTest(SimpleTestCase):
    def test_patch_panel_mixed_polish_shares_one_grid(self):
        items = ports('frontport', 'lc-apc', [f'A{i}' for i in range(1, 11)])
        items += ports('frontport', 'lc-upc', [f'B{i}' for i in range(1, 7)])
        blanks = []
        rects = auto_layout(items, Settings(adapter_ports=2, expected_ports=24), blanks=blanks)
        self.assertTrue(all(rects))
        # Expected ports: 8 blank positions after the last port.
        self.assertEqual(len(blanks), 8)
        self.assertGreater(blanks[0].x, rects[-1].x)
        # Duplex adapters: port 1 above port 2, port 3 below them, in the same column.
        self.assertEqual(rects[0].x, rects[1].x)
        self.assertLess(rects[0].y, rects[1].y)
        # UPC ports continue the APC grid with the same column spacing, no extra gap.
        self.assertAlmostEqual(rects[10].x - rects[8].x, rects[2].x - rects[0].x)
        # Everything stays between the rack ears.
        self.assertGreaterEqual(min(r.x for r in rects), EAR_WIDTH)
        self.assertLessEqual(max(r.x + r.w for r in rects), FACE_WIDTH - EAR_WIDTH)

    def test_expected_ports_leave_missing_numbers_blank_in_place(self):
        # Adapters 3 and 4 are missing from a 6-adapter panel: their positions stay blank.
        names = [f'Port {a} Fiber {f}' for a in (1, 2, 5, 6) for f in (1, 2)]
        items = ports('frontport', 'lc-upc', names)
        blanks = []
        rects = auto_layout(items, Settings(adapter_ports=2, expected_ports=12), blanks=blanks)
        self.assertEqual(len(blanks), 4)
        self.assertTrue(all(rects[3].x < b.x < rects[4].x for b in blanks))

    def test_switch_groups_and_bottom_numbering(self):
        items = ports('interface', '1000base-t', [f'1/1/{i}' for i in range(1, 49)])
        rects = auto_layout(items, Settings(rows=2, group_size=8, numbering_start='bottom'))
        # Bottom numbering: port 1 below port 2.
        self.assertGreater(rects[0].y, rects[1].y)
        # A wider step between port 8's column and port 9's than between port 6's and 7's.
        normal = rects[6].x - rects[4].x
        group_gap = rects[8].x - rects[6].x
        self.assertGreater(group_gap, normal)

    def test_module_ports_sit_inside_their_bay(self):
        items = ports('interface', '1000base-t', ['1', '2'])
        items.append(PortInfo(kind='modulebay', name='Bay 1', status='connected'))
        items += [PortInfo(kind='interface', name=f'Bay1/{i}', type='100gbase-x-qsfp28', bay='Bay 1') for i in (1, 2)]
        rects = auto_layout(items)
        bay = rects[2]
        for rect in rects[3:]:
            self.assertGreaterEqual(rect.x, bay.x)
            self.assertLessEqual(rect.x + rect.w, bay.x + bay.w + 0.01)

    def test_number_gap_scales_and_stays_with_its_port(self):
        port, left_neighbour = Rect(100, 40, 22, 19), Rect(60, 40, 22, 19)
        bounds = (44, 0, 956, 92)
        # Plenty of room above: the gap grows with the font size, up to a limit.
        _size, small = place_label(port, 'top', 6, 2, [port], bounds)
        _size, large = place_label(port, 'top', 12, 2, [port], bounds)
        self.assertAlmostEqual(large, 2 * small)
        # On the left, the number sits nearer its own port than the neighbour's.
        size, gap = place_label(port, 'left', 9, 2, [port, left_neighbour], bounds)
        free = port.x - (left_neighbour.x + left_neighbour.w)
        self.assertLess(gap, free - gap - size * 0.62 * 2)

    def test_row_count_set_by_hand_wins(self):
        # 96 single LC ports fit best on two rows, but a row count of 4 still gives 4 rows (1-4 in one column).
        items = ports('frontport', 'lc-upc', [str(i) for i in range(1, 97)])
        rects = auto_layout(items, Settings(rows=4))
        self.assertEqual(len({round(r.y, 2) for r in rects}), 4)
        self.assertTrue(all(r.x == rects[0].x for r in rects[:4]))
