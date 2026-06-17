import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split

BASE_DIR = os.path.dirname(__file__)
MODEL_DIR = os.path.join(BASE_DIR, "models")
MODEL_PATH = os.path.join(MODEL_DIR, "crop_model.joblib")

RANDOM_STATE = 42

def build_dataset():
    rows = []

    def add(soil, season, temp, ph, rain, crop):
        rows.append([soil, season, temp, ph, rain, crop])

    add('loamy','monsoon',27,6.5,1200,'Rice')
    add('loamy','summer',30,6.8,450,'Sorghum')
    add('black','summer',30,7.0,500,'Cotton')
    add('clayey','winter',18,6.8,700,'Wheat')
    add('sandy','summer',33,6.0,400,'Millet')
    add('red','monsoon',28,6.0,600,'Pulses')
    add('black','monsoon',26,7.2,1100,'Sugarcane')
    add('sandy','summer',32,6.5,300,'Groundnut')
    add('loamy','winter',20,6.5,300,'Lentils')

    base = list(rows)
    for _ in range(2000):
        soil, season, t, ph, r, crop = base[np.random.randint(len(base))]
        rows.append([
            soil,
            season,
            round(t + np.random.randn()*2, 1),
            round(min(9, max(3, ph + np.random.randn()*0.2)), 1),
            max(0, int(r + np.random.randn()*100)),
            crop
        ])

    return pd.DataFrame(rows, columns=['soil','season','temp','ph','rainfall','crop'])

def train_and_save():
    os.makedirs(MODEL_DIR, exist_ok=True)

    df = build_dataset()
    X = df[['soil','season','temp','ph','rainfall']]
    y = df['crop']

    pre = ColumnTransformer([
        ('cat', OneHotEncoder(handle_unknown='ignore'), ['soil','season']),
        ('num', StandardScaler(), ['temp','ph','rainfall'])
    ])

    model = Pipeline([
        ('pre', pre),
        ('rf', RandomForestClassifier(
            n_estimators=300,
            random_state=RANDOM_STATE,
            n_jobs=-1
        ))
    ])

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.15, random_state=RANDOM_STATE
    )

    model.fit(X_train, y_train)
    print("Accuracy:", model.score(X_test, y_test))

    joblib.dump(model, MODEL_PATH)
    print("Model saved at:", MODEL_PATH)

if __name__ == "__main__":
    train_and_save()
