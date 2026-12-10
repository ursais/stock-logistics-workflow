# Copyright 2020 Iryna Vyshnevska Camptocamp
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase


class StockPickingReturnLotTest(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.picking_obj = cls.env["stock.picking"]
        cls.partner = cls.env["res.partner"].create({"name": "Test"})
        cls.product = cls.env["product.product"].create(
            {
                "name": "test_product",
                "type": "consu",
                "is_storable": True,
                "tracking": "lot",
            }
        )
        cls.lot_1 = cls.env["stock.lot"].create(
            {"name": "000001", "product_id": cls.product.id}
        )
        cls.lot_2 = cls.env["stock.lot"].create(
            {"name": "000002", "product_id": cls.product.id}
        )
        cls.lot_3 = cls.env["stock.lot"].create(
            {"name": "000003", "product_id": cls.product.id}
        )
        cls.picking_type_out = cls.env.ref("stock.picking_type_out")
        cls.stock_location = cls.env.ref("stock.stock_location_stock")
        cls.customer_location = cls.env.ref("stock.stock_location_customers")
        cls.env["stock.quant"]._update_available_quantity(
            cls.product, cls.stock_location, 1, lot_id=cls.lot_1
        )
        cls.env["stock.quant"]._update_available_quantity(
            cls.product, cls.stock_location, 2, lot_id=cls.lot_2
        )
        cls.picking = cls.picking_obj.create(
            {
                "partner_id": cls.partner.id,
                "picking_type_id": cls.picking_type_out.id,
                "location_id": cls.stock_location.id,
                "location_dest_id": cls.customer_location.id,
                "move_ids": [
                    Command.create(
                        {
                            "reference": cls.product.name,
                            "product_id": cls.product.id,
                            "product_uom_qty": 3,
                            "uom_id": cls.product.uom_id.id,
                            "location_id": cls.stock_location.id,
                            "location_dest_id": cls.customer_location.id,
                        },
                    )
                ],
            }
        )
        cls.picking.action_confirm()
        cls.picking.move_ids.picked = True
        cls.picking._action_done()

    @classmethod
    def create_return_picking(cls, picking):
        action = picking.action_return()
        return cls.env["stock.picking"].browse(action["res_id"])

    def _create_picking(self, product=None):
        if not product:
            product = self.product
        picking = self.picking_obj.create(
            {
                "partner_id": self.partner.id,
                "picking_type_id": self.picking_type_out.id,
                "location_id": self.stock_location.id,
                "location_dest_id": self.customer_location.id,
                "move_ids": [
                    Command.create(
                        {
                            "reference": product.name,
                            "product_id": product.id,
                            "product_uom_qty": 1,
                            "uom_id": product.uom_id.id,
                            "location_id": self.stock_location.id,
                            "location_dest_id": self.customer_location.id,
                        },
                    ),
                ],
            }
        )
        self.env["stock.move"].create(
            {
                "picking_id": picking.id,
                "reference": product.name,
                "product_id": product.id,
                "product_uom_qty": 1,
                "uom_id": self.product.uom_id.id,
                "location_id": self.stock_location.id,
                "location_dest_id": self.customer_location.id,
            }
        )
        return picking

    def _create_validate_picking(self):
        picking = self._create_picking()
        picking.action_confirm()
        picking.move_ids.picked = True
        picking._action_done()
        return picking

    def test_restrict_qty(self):
        self.picking.picking_type_id.restrict_return_qty = True
        ret_pick = self.create_return_picking(self.picking)
        ret_pick.action_return_all()
        return_move = ret_pick.move_ids.filtered(
            lambda m, lot=self.lot_1: m.restrict_lot_id == lot
        )
        with self.assertRaisesRegex(
            UserError, "more quantities than delivered is not allowed"
        ):
            with self.env.cr.savepoint():
                return_move.product_uom_qty = 2

        self.picking.picking_type_id.restrict_return_qty = False
        return_move.product_uom_qty = 2
        ret_pick.action_confirm()
        ret_pick.action_assign()

    def test_incorrect_lot(self):
        self.picking.picking_type_id.restrict_return_qty = True
        ret_pick = self.create_return_picking(self.picking)
        ret_pick.action_return_all()
        return_move = ret_pick.move_ids.filtered(
            lambda m, lot=self.lot_1: m.restrict_lot_id == lot
        )
        return_move.restrict_lot_id = self.lot_3
        with self.assertRaisesRegex(
            UserError, "more quantities than delivered is not allowed"
        ):
            with self.env.cr.savepoint():
                ret_pick.button_validate()

        self.picking.picking_type_id.restrict_return_qty = False
        ret_pick.action_confirm()
        ret_pick.action_assign()

    def test_partial_return(self):
        ret_pick = self.create_return_picking(self.picking)
        self.assertEqual(len(ret_pick.move_ids), 2)
        ret_pick.action_return_all()
        move_1 = ret_pick.move_ids.filtered(
            lambda m, lot=self.lot_1: m.restrict_lot_id == lot
        )
        move_2 = ret_pick.move_ids.filtered(
            lambda m, lot=self.lot_2: m.restrict_lot_id == lot
        )
        self.assertEqual(move_1.product_uom_qty, 1)
        self.assertEqual(move_2.product_uom_qty, 2)
        move_2.product_uom_qty = 1
        ret_pick.action_confirm()
        ret_pick.action_assign()
        self.assertEqual(move_1.move_line_ids.lot_id, self.lot_1)
        self.assertEqual(move_2.move_line_ids.lot_id, self.lot_2)
        self.assertEqual(move_2.product_qty, 1)

    def test_full_return_after_partial_return(self):
        self.test_partial_return()
        ret_pick = self.create_return_picking(self.picking)
        ret_pick.action_return_all()
        move_1 = ret_pick.move_ids.filtered(
            lambda m, lot=self.lot_1: m.restrict_lot_id == lot
        )
        move_2 = ret_pick.move_ids.filtered(
            lambda m, lot=self.lot_2: m.restrict_lot_id == lot
        )
        self.assertFalse(move_1)
        self.assertEqual(move_2.product_uom_qty, 1)
        ret_pick.action_confirm()
        ret_pick.action_assign()
        self.assertEqual(move_2.move_line_ids.lot_id, self.lot_2)
        self.assertEqual(move_2.product_qty, 1)

    def test_multiple_move_same_product_different_lot(self):
        self.env["stock.quant"]._update_available_quantity(
            self.product, self.stock_location, 1, lot_id=self.lot_1
        )
        self.env["stock.quant"]._update_available_quantity(
            self.product, self.stock_location, 1, lot_id=self.lot_2
        )
        picking = self._create_validate_picking()
        ret_pick = self.create_return_picking(picking)
        self.assertEqual(len(ret_pick.move_ids), 2)
        ret_pick.action_return_all()
        move_1 = ret_pick.move_ids.filtered(
            lambda m, lot=self.lot_1: m.restrict_lot_id == lot
        )
        move_2 = ret_pick.move_ids.filtered(
            lambda m, lot=self.lot_2: m.restrict_lot_id == lot
        )
        self.assertEqual(move_1.product_uom_qty, 1)
        self.assertEqual(move_2.product_uom_qty, 1)
        ret_pick.action_confirm()
        ret_pick.action_assign()
        self.assertEqual(move_1.move_line_ids.lot_id, self.lot_1)
        self.assertEqual(move_2.move_line_ids.lot_id, self.lot_2)
        self.assertEqual(move_2.product_qty, 1)

    def test_multiple_move_same_product_same_lot(self):
        self.env["stock.quant"]._update_available_quantity(
            self.product, self.stock_location, 2, lot_id=self.lot_1
        )
        picking = self._create_validate_picking()
        ret_pick = self.create_return_picking(picking)
        self.assertEqual(len(ret_pick.move_ids), 2)
        ret_pick.action_return_all()
        moves = ret_pick.move_ids.filtered(
            lambda m, lot=self.lot_1: m.restrict_lot_id == lot
        )
        self.assertEqual(moves[0].product_uom_qty, 1)
        self.assertEqual(moves[1].product_uom_qty, 1)
        ret_pick.action_confirm()
        ret_pick.action_assign()
        self.assertEqual(moves.move_line_ids.lot_id, self.lot_1)
        self.assertEqual(moves[0].product_qty, 1)
        self.assertEqual(moves[1].product_qty, 1)
