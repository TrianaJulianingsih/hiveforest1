from decimal import Decimal, ROUND_HALF_UP


class BestEstimateCalculator:
    """
    Calculator untuk seluruh perhitungan Best Estimate.
    Tidak boleh ada query database di class ini.
    """

    ZERO = Decimal("0.00")
    HUNDRED = Decimal("100.00")

    @classmethod
    def to_decimal(cls, value):
        """
        Konversi seluruh nilai menjadi Decimal.
        """

        if value is None:
            return cls.ZERO

        return Decimal(str(value))

    @classmethod
    def round(cls, value, decimal_places=2):
        """
        Pembulatan angka.
        """

        quantize = Decimal("1." + ("0" * decimal_places))

        return cls.to_decimal(value).quantize(
            quantize,
            rounding=ROUND_HALF_UP,
        )

    @classmethod
    def calculate_average_value(
        cls,
        avg_hjp,
        avg_unit,
    ):
        """
        Average Value = Average HJP x Average Unit
        """

        return cls.round(cls.to_decimal(avg_hjp) * cls.to_decimal(avg_unit))

    @classmethod
    def calculate_target_value(
        cls,
        target_hjp,
        target_unit,
    ):
        """
        Target Value = Target HJP x Target Unit
        """

        return cls.round(cls.to_decimal(target_hjp) * cls.to_decimal(target_unit))

    @classmethod
    def calculate_be_value(
        cls,
        target_hjp,
        be_unit,
    ):
        """
        BE Value = Target HJP x BE Unit
        """

        return cls.round(cls.to_decimal(target_hjp) * cls.to_decimal(be_unit))

    @classmethod
    def calculate_growth(
        cls,
        current_value,
        previous_value,
    ):
        """
        Growth (%) =
        ((Current - Previous) / Previous) x 100
        """

        previous_value = cls.to_decimal(previous_value)

        if previous_value == cls.ZERO:
            return cls.ZERO

        current_value = cls.to_decimal(current_value)

        return cls.round(
            ((current_value - previous_value) / previous_value) * cls.HUNDRED
        )

    @classmethod
    def calculate_achievement(
        cls,
        actual_value,
        target_value,
    ):
        """
        Achievement (%) =
        Actual / Target x 100
        """

        target_value = cls.to_decimal(target_value)

        if target_value == cls.ZERO:
            return cls.ZERO

        actual_value = cls.to_decimal(actual_value)

        return cls.round((actual_value / target_value) * cls.HUNDRED)

    @classmethod
    def calculate_total(cls, values):
        """
        Menjumlahkan seluruh nilai Decimal.
        """

        total = cls.ZERO

        for value in values:
            total += cls.to_decimal(value)

        return cls.round(total)

    @classmethod
    def calculate_average(cls, values):
        """
        Rata-rata.
        """

        if not values:
            return cls.ZERO

        total = cls.calculate_total(values)

        return cls.round(total / Decimal(len(values)))
