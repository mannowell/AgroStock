from flask_wtf import FlaskForm
from wtforms import FloatField, IntegerField, StringField
from wtforms.validators import DataRequired, Length, NumberRange, Optional


class OrcamentoForm(FlaskForm):
    nome_empresa = StringField(
        "Nome da Empresa", validators=[DataRequired(), Length(max=100)]
    )
    alimento = StringField(
        "Produto / Alimento", validators=[DataRequired(), Length(max=100)]
    )
    quantidade = IntegerField(
        "Quantidade",
        validators=[
            DataRequired(),
            NumberRange(min=1, message="Quantidade deve ser pelo menos 1"),
        ],
        default=1,
    )
    valor_alimento = FloatField(
        "Valor Unitário (R$)",
        validators=[
            DataRequired(),
            NumberRange(min=0, message="Valor deve ser maior ou igual a zero"),
        ],
    )


class AlimentoForm(FlaskForm):
    nome = StringField("Nome", validators=[DataRequired(), Length(max=50)])
    quantidade = IntegerField(
        "Quantidade",
        validators=[
            DataRequired(),
            NumberRange(min=0, message="Quantidade deve ser maior ou igual a zero"),
        ],
    )
    tipo_animal = StringField(
        "Tipo de Animal", validators=[DataRequired(), Length(max=20)]
    )
    reserva = IntegerField(
        "Reserva (estoque mínimo)",
        validators=[
            Optional(),
            NumberRange(min=0, message="Reserva deve ser maior ou igual a zero"),
        ],
    )
