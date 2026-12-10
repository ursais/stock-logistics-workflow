# Copyright 2020 Iryna Vyshnevska Camptocamp
# Copyright 2024 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import api, models


class StockMove(models.Model):
    _inherit = "stock.move"

    @api.model
    def get_returned_restricted_quantity(self, stock_move, exclude_move=None):
        """Return remaining deliverable returnable quantity per `restrict_lot_id`."""
        if not self or not self.restrict_lot_id:
            return super().get_returned_restricted_quantity(
                stock_move, exclude_move=exclude_move
            )
        self.ensure_one()
        lot = self.restrict_lot_id
        shipped_qty = sum(
            stock_move.move_line_ids.filtered(lambda sml: sml.lot_id == lot).mapped(
                "quantity"
            )
        )
        returned_qty = 0.0
        for dest_move in stock_move.move_dest_ids:
            if exclude_move and dest_move == exclude_move:
                continue
            if (
                dest_move.origin_returned_move_id
                and dest_move.origin_returned_move_id != stock_move
            ):
                continue
            if dest_move.state in {"partially_available", "assigned", "done"}:
                returned_qty += sum(
                    dest_move.move_line_ids.filtered(lambda sml: sml.lot_id == lot).mapped(
                        "quantity"
                    )
                )
        return max(shipped_qty - returned_qty, 0.0)
