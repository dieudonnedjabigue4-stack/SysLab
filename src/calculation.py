import numpy as np
from scipy import signal
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import io
import base64


def simulate_system(numerator, denominator, input_type, duration=10):

    # Création de la fonction de transfert
    system = signal.TransferFunction(numerator, denominator)

    # Création du temps de simulation
    t = np.linspace(0, duration, 1000)

    # Calcul de la réponse du système
    if input_type == "step":
        t, y = signal.step(system, T=t)
        label = "Réponse indicielle"

    elif input_type == "impulse":
        t, y = signal.impulse(system, T=t)
        label = "Réponse impulsionnelle"

    elif input_type == "ramp":
        u = t
        t, y, _ = signal.lsim(system, U=u, T=t)
        label = "Réponse à une rampe"

    else:
        raise ValueError("Type d'entrée invalide")

    # Création du graphique
    plt.figure(figsize=(9, 5))

    plt.plot(t, y, linewidth=2, label=label)
    plt.xlabel("Temps (secondes)")
    plt.ylabel("Amplitude")
    plt.title(label)
    plt.grid(True)
    plt.legend()

    # Conversion du graphique en image
    buffer = io.BytesIO()

    plt.tight_layout()
    plt.savefig(buffer, format="png")
    plt.close()

    buffer.seek(0)

    image = base64.b64encode(
        buffer.read()
    ).decode("utf-8")

    # Calcul des caractéristiques
    order = len(denominator) - 1

    dc_gain = None

    if denominator[-1] != 0:
        dc_gain = numerator[-1] / denominator[-1]

    metrics = {
        "order": order,
        "dc_gain": round(float(dc_gain), 4)
        if dc_gain is not None else "Non défini"
    }

    # Caractéristiques de la réponse indicielle
    if input_type == "step":

        final_value = float(y[-1])

        if abs(final_value) > 1e-9:

            overshoot = max(
                0,
                (np.max(y) - final_value)
                / abs(final_value) * 100
            )

            tolerance = 0.02 * abs(final_value)

            outside = np.where(
                np.abs(y - final_value) > tolerance
            )[0]

            if len(outside) == 0:
                settling_time = 0

            elif outside[-1] < len(t) - 1:
                settling_time = round(
                    float(t[outside[-1] + 1]), 4
                )

            else:
                settling_time = "Non atteint"

            metrics["overshoot"] = round(
                float(overshoot), 2
            )

            metrics["settling_time"] = settling_time

    return image, metrics