"""Petit entraînement scikit-learn pour la V4 (mesuré par cAdvisor)."""
import os
import time
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier

DUREE = int(os.environ.get("DUREE", "30"))

X, y = make_classification(n_samples=5000, n_features=20, random_state=0)
debut = time.time()
while time.time() - debut < DUREE:
    RandomForestClassifier(n_estimators=50, random_state=0).fit(X, y)
print("Entraînement terminé")