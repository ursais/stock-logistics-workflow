# Copyright 2020 Iryna Vyshnevska Camptocamp
# Copyright 2024 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from collections import defaultdict

from odoo import models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _get_qty_by_lot(self, move):
        """Get all quantities that were shipped out, per lot."""
        qties = defaultdict(float)
        for sml in move.move_line_ids:
            qties[sml.lot_id] += sml.quantity
        for dest_move in move.move_dest_ids:
            if dest_move.origin_returned_move_id == move:
                for sml in dest_move.move_line_ids:
                    qties[sml.lot_id] -= sml.quantity
        return qties

    def _create_return(self):
        new_picking = super()._create_return()
        extra_moves_vals = []
        for move in new_picking.move_ids:
            orig_move = move.origin_returned_move_id
            if not orig_move or orig_move.product_id.tracking == "none":
                continue
            qties = self._get_qty_by_lot(orig_move)
            if not qties:
                continue
            first = True
            for lot, qty in qties.items():
                if not lot or qty <= 0:
                    continue
                if first:
                    move.restrict_lot_id = lot.id
                    first = False
                else:
                    vals = new_picking._prepare_return_move_default_values(orig_move)
                    vals["restrict_lot_id"] = lot.id
                    extra_moves_vals.append(orig_move.copy_data(vals)[0])
        if extra_moves_vals:
            self.env["stock.move"].create(extra_moves_vals)
        return new_picking
