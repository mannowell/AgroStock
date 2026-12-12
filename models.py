from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
migrate = Migrate()

# Limiar de alerta quando o item não tem reserva (estoque mínimo) definida.
RESERVA_PADRAO = 10


class Alimento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), nullable=False)
    quantidade = db.Column(db.Integer, nullable=False)
    tipo_animal = db.Column(db.String(20), nullable=False)
    # Estoque mínimo desejado; None = usar RESERVA_PADRAO.
    reserva = db.Column(db.Integer)

    @property
    def estoque_minimo(self):
        return self.reserva if self.reserva is not None else RESERVA_PADRAO

    @property
    def critico(self):
        """Abaixo do estoque mínimo (reserva, ou o padrão de 10)."""
        return self.quantidade < self.estoque_minimo

    @property
    def quantidade_reposicao(self):
        """Quanto pedir para voltar ao estoque mínimo (0 se não crítico)."""
        return max(0, self.estoque_minimo - self.quantidade)

    def to_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "quantidade": self.quantidade,
            "tipo_animal": self.tipo_animal,
            "reserva": self.reserva,
            "estoque_minimo": self.estoque_minimo,
            "critico": self.critico,
        }
