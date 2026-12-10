# Copyright 2020 Tecnativa - Carlos Roca
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import api, models
from odoo.exceptions import UserError
from odoo.tools import float_compare


class StockMove(models.Model):
    _inherit = "stock.move"

    @api.constrains("product_uom_qty")
    def _check_restricted_return_quantity(self):
        precision = self.env["decimal.precision"].precision_get("Product Unit")
        for move in self:
            orig_move = move.origin_returned_move_id
            if (
                not orig_move
                or move.state == "cancel"
                or not orig_move.picking_id.picking_type_id.restrict_return_qty
            ):
                continue
            allowed_qty = move.get_returned_restricted_quantity(
                orig_move, exclude_move=move
            )
            if float_compare(move.product_uom_qty, allowed_qty, precision_digits=precision) > 0:
                raise UserError(
                    self.env._("Return more quantities than delivered is not allowed.")
                )

    def get_returned_restricted_quantity(self, stock_move, exclude_move=None):
        """Return remaining deliverable quantity available to return for `stock_move`."""
        qty = stock_move.product_qty
        for dest_move in stock_move.move_dest_ids:
            if exclude_move and dest_move == exclude_move:
                continue
            if (
                dest_move.origin_returned_move_id
                and dest_move.origin_returned_move_id != stock_move
            ):
                continue
            for line in dest_move.move_line_ids:
                if line.state in {"partially_available", "assigned", "done"}:
                    qty -= line.quantity
        return max(qty, 0.0)
