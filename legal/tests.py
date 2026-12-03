import datetime as dt
from unittest import TestCase

from .holidays import (
    CO,
    US,
    easter_sunday,
    holiday_name,
    holidays_for,
    is_holiday,
    is_rest_day,
)

# Domingos de Pascua conocidos, para anclar el algoritmo.
EASTER = {
    2024: dt.date(2024, 3, 31),
    2025: dt.date(2025, 4, 20),
    2026: dt.date(2026, 4, 5),
    2027: dt.date(2027, 3, 28),
    2030: dt.date(2030, 4, 21),
}


class EasterTests(TestCase):
    def test_coincide_con_las_fechas_conocidas(self):
        for year, day in EASTER.items():
            self.assertEqual(easter_sunday(year), day, year)

    def test_siempre_cae_en_domingo(self):
        for year in range(2020, 2041):
            self.assertEqual(easter_sunday(year).weekday(), 6, year)


class ColombiaTests(TestCase):
    """Ley 51 de 1983: varios festivos de fecha fija se corren al lunes siguiente."""

    # Días de descanso por año. Son 18 salvo cuando dos celebraciones caen en el
    # mismo lunes: ese año hay 17 días festivos, no 18 (2025 y 2030).
    DIAS_POR_ANIO = {2024: 18, 2025: 17, 2026: 18, 2027: 18, 2028: 18, 2029: 18, 2030: 17}

    def test_dias_festivos_por_anio(self):
        for year, esperados in self.DIAS_POR_ANIO.items():
            self.assertEqual(len(holidays_for(CO, year)), esperados, year)

    def test_dos_celebraciones_el_mismo_dia_son_un_solo_festivo(self):
        """En 2025, San Pedro y San Pablo trasladado cae el mismo lunes que el
        Sagrado Corazón: es un día de descanso con dos nombres, no dos días."""
        nombre = holiday_name(CO, dt.date(2025, 6, 30))
        self.assertIn("San Pedro y San Pablo", nombre)
        self.assertIn("Sagrado Corazón de Jesús", nombre)

    def test_los_de_fecha_fija_no_se_mueven(self):
        fijos = [(1, 1), (5, 1), (7, 20), (8, 7), (12, 8), (12, 25)]
        for year in (2025, 2026, 2027):
            for month, day in fijos:
                fecha = dt.date(year, month, day)
                self.assertTrue(is_holiday(CO, fecha), fecha)

    def test_los_trasladables_caen_siempre_en_lunes(self):
        trasladables = [
            "Reyes Magos",
            "San José",
            "San Pedro y San Pablo",
            "Asunción de la Virgen",
            "Día de la Raza",
            "Todos los Santos",
            "Independencia de Cartagena",
            "Ascensión del Señor",
            "Corpus Christi",
            "Sagrado Corazón de Jesús",
        ]
        for year in (2025, 2026, 2027):
            festivos = holidays_for(CO, year)
            for nombre in trasladables:
                # Un día puede llevar dos nombres cuando dos celebraciones coinciden.
                fechas = [fecha for fecha, texto in festivos.items() if nombre in texto]
                self.assertEqual(len(fechas), 1, f"{nombre} {year}")
                self.assertEqual(fechas[0].weekday(), 0, f"{nombre} {year}")

    def test_semana_santa_de_2026(self):
        """Pascua 2026 es el 5 de abril: jueves 2 y viernes 3."""
        self.assertEqual(holiday_name(CO, dt.date(2026, 4, 2)), "Jueves Santo")
        self.assertEqual(holiday_name(CO, dt.date(2026, 4, 3)), "Viernes Santo")
        self.assertFalse(is_holiday(CO, dt.date(2026, 4, 5)))  # el domingo no se lista

    def test_reyes_de_2026_se_corre_del_martes_al_lunes_12(self):
        self.assertEqual(dt.date(2026, 1, 6).weekday(), 1)  # martes
        self.assertFalse(is_holiday(CO, dt.date(2026, 1, 6)))
        self.assertEqual(holiday_name(CO, dt.date(2026, 1, 12)), "Reyes Magos")

    def test_un_trasladable_que_ya_cae_en_lunes_se_queda(self):
        # 1 de noviembre de 2027 es lunes.
        self.assertEqual(dt.date(2027, 11, 1).weekday(), 0)
        self.assertEqual(holiday_name(CO, dt.date(2027, 11, 1)), "Todos los Santos")

    def test_dia_de_descanso_es_domingo_o_festivo(self):
        self.assertTrue(is_rest_day(CO, dt.date(2026, 12, 25)))  # festivo
        self.assertTrue(is_rest_day(CO, dt.date(2026, 12, 6)))  # domingo
        self.assertFalse(is_rest_day(CO, dt.date(2026, 12, 2)))  # miércoles normal


class UnitedStatesTests(TestCase):
    def test_once_festivos_federales(self):
        for year in range(2024, 2031):
            self.assertEqual(len(holidays_for(US, year)), 11, year)

    def test_los_de_dia_de_la_semana(self):
        festivos = holidays_for(US, 2026)
        por_nombre = {nombre: fecha for fecha, nombre in festivos.items()}  # 2026 no tiene coincidencias
        self.assertEqual(por_nombre["Martin Luther King Jr. Day"], dt.date(2026, 1, 19))
        self.assertEqual(por_nombre["Memorial Day"], dt.date(2026, 5, 25))
        self.assertEqual(por_nombre["Labor Day"], dt.date(2026, 9, 7))
        self.assertEqual(por_nombre["Thanksgiving Day"], dt.date(2026, 11, 26))
        for fecha in (
            por_nombre["Martin Luther King Jr. Day"],
            por_nombre["Memorial Day"],
            por_nombre["Labor Day"],
        ):
            self.assertEqual(fecha.weekday(), 0)
        self.assertEqual(por_nombre["Thanksgiving Day"].weekday(), 3)

    def test_un_festivo_en_sabado_se_observa_el_viernes(self):
        # 4 de julio de 2026 cae sábado: se observa el viernes 3.
        self.assertEqual(dt.date(2026, 7, 4).weekday(), 5)
        self.assertTrue(is_holiday(US, dt.date(2026, 7, 3)))
        self.assertFalse(is_holiday(US, dt.date(2026, 7, 4)))

    def test_un_festivo_en_domingo_se_observa_el_lunes(self):
        # 25 de diciembre de 2033 cae domingo: se observa el lunes 26.
        self.assertEqual(dt.date(2033, 12, 25).weekday(), 6)
        self.assertTrue(is_holiday(US, dt.date(2033, 12, 26)))


class CalendariosSeparadosTests(TestCase):
    def test_cada_pais_tiene_el_suyo(self):
        self.assertTrue(is_holiday(CO, dt.date(2026, 8, 7)))  # Boyacá
        self.assertFalse(is_holiday(US, dt.date(2026, 8, 7)))
        self.assertTrue(is_holiday(US, dt.date(2026, 11, 26)))  # Thanksgiving
        self.assertFalse(is_holiday(CO, dt.date(2026, 11, 26)))

    def test_un_pais_desconocido_no_tiene_festivos(self):
        self.assertEqual(holidays_for("XX", 2026), {})
        self.assertFalse(is_holiday("", dt.date(2026, 1, 1)))
