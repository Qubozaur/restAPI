"""orders reference products

Orders used to store the product name typed in by the client. Now they point to a row
in the products table. Existing orders are kept: for every product name that is not in
the products table yet, a product is created (with stock 0), and the order is linked to it.

Revision ID: 54eab3190237
Revises: 5e30b290ca9e
Create Date: 2026-12-06 22:06:36.812357

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '54eab3190237'
down_revision: Union[str, Sequence[str], None] = '5e30b290ca9e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 1. Add the new column as nullable, because existing rows have no value for it yet.
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.add_column(sa.Column('product_id', sa.Integer(), nullable=True))

    # 2. Move the data: create missing products from old orders and link the orders to them.
    op.execute(
        """
        INSERT INTO products (name, description, price, stock)
        SELECT product, '', MAX(unit_price), 0
        FROM orders
        WHERE product NOT IN (SELECT name FROM products)
        GROUP BY product
        """
    )
    op.execute(
        """
        UPDATE orders
        SET product_id = (SELECT MIN(products.id) FROM products WHERE products.name = orders.product)
        """
    )

    # 3. Every order has a product now, so the column can become NOT NULL and the old one can go.
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.alter_column('product_id', existing_type=sa.Integer(), nullable=False)
        batch_op.create_index(batch_op.f('ix_orders_product_id'), ['product_id'], unique=False)
        batch_op.create_foreign_key(batch_op.f('fk_orders_product_id_products'), 'products', ['product_id'], ['id'])
        batch_op.drop_column('product')


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.add_column(sa.Column('product', sa.VARCHAR(length=200), nullable=True))

    op.execute(
        """
        UPDATE orders
        SET product = (SELECT products.name FROM products WHERE products.id = orders.product_id)
        """
    )

    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.alter_column('product', existing_type=sa.VARCHAR(length=200), nullable=False)
        batch_op.drop_constraint(batch_op.f('fk_orders_product_id_products'), type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_orders_product_id'))
        batch_op.drop_column('product_id')
