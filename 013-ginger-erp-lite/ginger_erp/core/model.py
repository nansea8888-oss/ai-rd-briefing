# -*- coding: utf-8 -*-
"""模型层：Decimal 转换 + 字段校验（纯函数，无 IO）。

所有金额/重量/单价一律用 :class:`decimal.Decimal` 处理，禁止 float。
"""

import datetime
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext

# SPEC §6.1：Decimal 上下文 prec = 28，中间计算全程不舍入
getcontext().prec = 28

MSG_INVALID = '请输入有效数字'

ZERO = Decimal(0)
HUNDRED = Decimal(100)
MAX_WEIGHT = Decimal('100000')
MAX_PRICE = Decimal('10000')
MAX_FREIGHT = Decimal('100000')
MAX_AMOUNT = Decimal('1000000')

DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')

UNIT_JIN = '元/斤'
UNIT_KG = '元/公斤'


class ValidationError(ValueError):
    """字段校验失败，消息可直接展示给用户。"""


# --------------------------------------------------------------------------
# 基础转换
# --------------------------------------------------------------------------
def to_decimal(text):
    """把界面/CSV 文本转成有限 Decimal；nan/inf/非数字一律拒绝。"""
    if text is None:
        raise ValidationError(MSG_INVALID)
    if isinstance(text, Decimal):
        if not text.is_finite():
            raise ValidationError(MSG_INVALID)
        return text
    try:
        s = str(text).strip()
    except Exception:
        raise ValidationError(MSG_INVALID)
    if not s:
        raise ValidationError(MSG_INVALID)
    try:
        value = Decimal(s)
    except (InvalidOperation, ValueError, ArithmeticError):
        raise ValidationError(MSG_INVALID)
    if not value.is_finite():
        raise ValidationError(MSG_INVALID)
    return value


def decimal_places(value):
    """返回小数位数（Decimal('1.2300') -> 4）。"""
    exponent = value.as_tuple().exponent
    if not isinstance(exponent, int):
        raise ValidationError(MSG_INVALID)
    return -exponent if exponent < 0 else 0


def as_text(value):
    """Decimal -> 存库原文（不用科学计数法，不截断）。"""
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValidationError(MSG_INVALID)
        return format(value, 'f')
    return str(value)


# --------------------------------------------------------------------------
# 单字段校验（消息与 SPEC §6 / ACCEPTANCE J 组逐字对齐）
# --------------------------------------------------------------------------
def parse_text(text, label, max_len=50):
    value = '' if text is None else str(text).strip()
    if not value:
        raise ValidationError('请填写' + label)
    if len(value) > max_len:
        raise ValidationError('%s最多 %d 字' % (label, max_len))
    return value


def parse_weight(text):
    value = to_decimal(text)
    if value <= 0:
        raise ValidationError('重量必须大于 0')
    if decimal_places(value) > 3:
        raise ValidationError('重量最多 3 位小数')
    if value > MAX_WEIGHT:
        raise ValidationError('重量过大')
    return value


def parse_price(text):
    value = to_decimal(text)
    if value <= 0:
        raise ValidationError('单价必须大于 0')
    if decimal_places(value) > 4:
        raise ValidationError('单价最多 4 位小数')
    if value > MAX_PRICE:
        raise ValidationError('单价过大')
    return value


def parse_freight(text):
    raw = '0' if text is None or str(text).strip() == '' else text
    value = to_decimal(raw)
    if value < 0:
        raise ValidationError('运费不能为负数')
    if decimal_places(value) > 2:
        raise ValidationError('运费最多 2 位小数')
    if value > MAX_FREIGHT:
        raise ValidationError('运费过大')
    return value


def parse_loss_rate(text):
    raw = '0' if text is None or str(text).strip() == '' else text
    value = to_decimal(raw)
    if value < 0 or value >= HUNDRED:
        raise ValidationError('损耗率必须在 0 到 100 之间（不含 100）')
    if decimal_places(value) > 2:
        raise ValidationError('损耗率最多 2 位小数')
    return value


def parse_note(text, max_len=200):
    value = '' if text is None else str(text)
    value = value.strip()
    if len(value) > max_len:
        raise ValidationError('备注最多 %d 字' % max_len)
    return value


def parse_date(text, today=None):
    value = '' if text is None else str(text).strip()
    if not DATE_RE.match(value):
        raise ValidationError('日期格式应为 YYYY-MM-DD')
    try:
        parsed = datetime.date(int(value[0:4]), int(value[5:7]), int(value[8:10]))
    except ValueError:
        raise ValidationError('日期格式应为 YYYY-MM-DD')
    if today is None:
        today = datetime.date.today()
    if parsed > today:
        raise ValidationError('日期不能晚于今天')
    return value


def parse_price_unit(text):
    value = UNIT_JIN if text is None or str(text).strip() == '' else str(text).strip()
    if value not in (UNIT_JIN, UNIT_KG):
        raise ValidationError('价格单位只能是「元/斤」或「元/公斤」')
    return value


# --------------------------------------------------------------------------
# 整条记录校验
# --------------------------------------------------------------------------
def _check_amount(weight, price, freight):
    amount = weight * price + freight
    if amount > MAX_AMOUNT:
        raise ValidationError('单笔金额过大')
    return amount


def validate_purchase(values, today=None):
    """校验并归一化一条进货记录，返回可直接入库的 TEXT 字典。"""
    buy_date = parse_date(values.get('buy_date'), today)
    supplier = parse_text(values.get('supplier'), '供应商')
    variety = parse_text(values.get('variety'), '品种')
    weight = parse_weight(values.get('weight_jin'))
    price = parse_price(values.get('unit_price'))
    freight = parse_freight(values.get('freight'))
    loss_rate = parse_loss_rate(values.get('loss_rate'))
    note = parse_note(values.get('note'))
    _check_amount(weight, price, freight)
    return {
        'buy_date': buy_date,
        'supplier': supplier,
        'variety': variety,
        'weight_jin': as_text(weight),
        'unit_price': as_text(price),
        'freight': as_text(freight),
        'loss_rate': as_text(loss_rate),
        'note': note,
    }


def validate_sale(values, today=None):
    """校验并归一化一条销售记录；元/公斤 在这里用 Decimal 转成元/斤。"""
    sell_date = parse_date(values.get('sell_date'), today)
    customer = parse_text(values.get('customer'), '客户')
    variety = parse_text(values.get('variety'), '品种')
    weight = parse_weight(values.get('weight_jin'))
    price = parse_price(values.get('unit_price'))
    unit = parse_price_unit(values.get('price_unit'))
    note = parse_note(values.get('note'))
    if unit == UNIT_KG:
        # 内部一律存元/斤；除法用 Decimal，可能产生 5 位小数，合法
        price = price / Decimal(2)
    _check_amount(weight, price, ZERO)
    return {
        'sell_date': sell_date,
        'customer': customer,
        'variety': variety,
        'weight_jin': as_text(weight),
        'unit_price': as_text(price),
        'price_unit': unit,
        'note': note,
    }


# --------------------------------------------------------------------------
# 显示格式（只在显示 / 写 CSV 时舍入）
# --------------------------------------------------------------------------
def fmt_money(value):
    return str(Decimal(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def fmt_weight(value):
    return str(Decimal(value).quantize(Decimal('0.001'), rounding=ROUND_HALF_UP))


def fmt_unit_cost(value):
    return str(Decimal(value).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP))


def fmt_pct(value):
    return str(Decimal(value).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))


def fmt_price(value):
    return str(Decimal(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
