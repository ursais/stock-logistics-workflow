# Copyright 2020 Tecnativa - Carlos Roca
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import models
from odoo.exceptions import UserError
from odoo.tools import float_compare


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def action_return_all(self):
        res = super().action_return_all()
        if self.return_id:
            for return_move in self.move_ids.filtered(
                lambda m: m.state not in ("done", "cancel") and m.origin_returned_move_id
            ):
                orig_move = return_move.origin_returned_move_id
                return_move.product_uom_qty = return_move.get_returned_restricted_quantity(
                    orig_move, exclude_move=return_move
                )
        return res

    def button_validate(self):
        precision = self.env["decimal.precision"].precision_get("Product Unit")
        for picking in self:
            for move in picking.move_ids:
                orig_move = move.origin_returned_move_id
                if (
                    orig_move
                    and orig_move.picking_id.picking_type_id.restrict_return_qty
                ):
                    allowed_qty = move.get_returned_restricted_quantity(
                        orig_move, exclude_move=move
                    )
                    if (
                        float_compare(
                            move.quantity or move.product_uom_qty,
                            allowed_qty,
                            precision_digits=precision,
                        )
                        > 0
                    ):
                        raise UserError(
                            self.env._(
                                "Return more quantities than delivered is not allowed."
                            )
                        )
        return super().button_validate()
