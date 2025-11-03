import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error as mse
from sklearn.preprocessing import RobustScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestRegressor
from xgboost import XGBRegressor
from sklearn.base import BaseEstimator, TransformerMixin
import joblib

np.random.seed(14)


class AreaPerBedroomTransformer(BaseEstimator, TransformerMixin):
    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = X.copy()
        if 'bedroom' in X.columns:
            X['area_per_bedroom'] = X['area'] / X['bedroom'].replace(0, 1)
        else:
            X['area_per_bedroom'] = X['area']
        return X


# Load and preprocess data
df = pd.read_csv('realestate.csv')
df.dropna(inplace=True)

# Drop location since it’s redundant with city
if 'location' in df.columns:
    df = df.drop(columns=['location'])


# Log-transform price
df['price'] = np.log1p(df['price'])

# Filter invalid data
df = df[(df['price'] > 0) & (df['area'] > 0)]

# Define features
cat_columns = ['city','purpose', 'category']
num_columns = ['area']
if 'bathroom' in df.columns:
    num_columns.append('bathroom')
if 'bedroom' in df.columns:
    num_columns.append('bedroom')
derived_columns = ['area_per_bedroom']

X = df.drop('price', axis=1)
Y = df['price']

# Train-test split with stratification by price bins
df['price_bin'] = pd.qcut(df['price'], q=10, labels=False, duplicates='drop')
X_train, X_test, Y_train, Y_test = train_test_split(
    X, Y, test_size=0.2, random_state=42, stratify=df['price_bin'])

# Define models and hyperparameters
model_dict = {
    LinearRegression(): {},
    RandomForestRegressor(): {
        'mode__n_estimators': [100, 200],
        'mode__min_samples_leaf': [1, 2],
        'mode__max_depth': [10, None]
    },
    XGBRegressor(): {
        'mode__n_estimators': [100, 200],
        'mode__learning_rate': [0.01, 0.1],
        'mode__max_depth': [3, 5]

    }
}
best_models = []
values =[]

for model, params in model_dict.items():
    print(f"\nTraining model: {model.__class__.__name__}")
    try:
        # Preprocessing pipeline
        preprocessing = ColumnTransformer(
            transformers=[
                ('cat', OneHotEncoder(handle_unknown='ignore'), cat_columns),
                ('num', RobustScaler(), num_columns + derived_columns)
            ])

        pipe = Pipeline([
            ('area_per_bedroom', AreaPerBedroomTransformer()),
            ('prep', preprocessing),
            ('mode', model)
        ])

        model_ind = GridSearchCV(pipe, param_grid=params,
                                 cv=5, scoring='neg_mean_squared_error', n_jobs=-1)
        model_ind.fit(X_train, Y_train)

        best_estimators = model_ind.best_estimator_
        best_params = model_ind.best_params_

        # Predict and clip predictions
        y_pred = best_estimators.predict(X_test)
        max_price = df['price'].apply(np.expm1).max()
        y_pred = np.clip(y_pred, np.log1p(100), np.log1p(max_price))


        error = mse(y_pred, Y_test)
        rmse = np.sqrt(error)
        score = best_estimators.score(X_test, Y_test)

        best_models.append({
            'name': model.__class__.__name__,
            'model': best_estimators,
            'params': best_params,
            'rmse': rmse,
            'score': score
        })
        print(f"{model.__class__.__name__} MSE: {error} RMSE: {rmse}")
        print(f"R² Score: {score}")

        # Segment RMSE by city
        for city in X_test['city'].unique():
            mask = X_test['city'] == city
            rmse_city = np.sqrt(mse(y_pred[mask], Y_test[mask]))
            print(f"RMSE for {city}: {rmse_city}")

    except Exception as e:
        print(f"Error training {model.__class__.__name__}: {e}")

# Select best model
sorted_models = sorted(best_models, key=lambda x: x['rmse'])
best_model_info = sorted_models[0]
print("\nBest Model Summary:")
print(f"Model Name: {best_model_info['name']}")
print(f"Best Params: {best_model_info['params']}")
print(f"RMSE: {best_model_info['rmse']}")

print(f"R² Score: {best_model_info['score']}")

# Extract model names and their scores
model_names = [m['name'] for m in best_models]
scores = [m['score'] for m in best_models]
rmses = [m['rmse'] for m in best_models]

# Plot R² Score (Accuracy)


neew_data = [
    ['Kathmandu', 3500.0,  'rent', 2, 3],
    ['Kathmandu', 6673.875,  'sale', 0, 0]
]
neew_columns = ['city', 'area',  'purpose', 'bathroom', 'bedroom']
# Predict on new data
neew = pd.DataFrame(neew_data, columns=neew_columns)

prediction = np.expm1(best_model_info['model'].predict(neew))
print("\nPredictions for new data (in original price scale):")
for i, pred in enumerate(prediction):
    print(f"Sample {i+1}: ${pred:.2f}")

# Save the best model/
joblib.dump(best_model_info['model'], 'best_model_s.pkl')
