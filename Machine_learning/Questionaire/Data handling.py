#!/usr/bin/env python
# coding: utf-8

# In[1]:


import pandas as pd
import numpy as np

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
import pickle

df = pd.read_excel("dataset 1.xlsx")

# clean column names
df.columns = df.columns.str.strip().str.replace("\n","", regex=False)

df.head()


# In[5]:


if "ID Number" in df.columns:
    df.drop(columns=["ID Number"], inplace=True)
num_cols = df.select_dtypes(include=np.number).columns
cat_cols = df.select_dtypes(exclude=np.number).columns

# numeric → fill with median
for col in num_cols:
    df[col] = df[col].fillna(df[col].median())

# categorical → fill with mode
for col in cat_cols:
    df[col] = df[col].fillna(df[col].mode()[0])


# In[7]:


for col in num_cols:
    Q1 = df[col].quantile(0.25)
    Q3 = df[col].quantile(0.75)
    IQR = Q3 - Q1

    lower = Q1 - 1.5 * IQR
    upper = Q3 + 1.5 * IQR

    df[col] = np.clip(df[col], lower, upper)


# In[8]:


df["COPD GOLD"].value_counts()


# In[9]:


def generate_synthetic(df, target_size=1000):

    synthetic_rows = []
    num_cols = df.select_dtypes(include=np.number).columns
    cat_cols = df.select_dtypes(exclude=np.number).columns

    while len(df) + len(synthetic_rows) < target_size:

        row = df.sample(1).iloc[0].copy()

        # numeric variation
        for col in num_cols:
            std = df[col].std()
            if std > 0:
                noise = np.random.normal(0, std*0.03)
                row[col] = max(0, row[col] + noise)

        # categorical variation
        for col in cat_cols:
            row[col] = np.random.choice(df[col].unique())

        synthetic_rows.append(row)

    synthetic_df = pd.DataFrame(synthetic_rows)

    return pd.concat([df, synthetic_df], ignore_index=True)


# In[10]:


df_big = generate_synthetic(df, 1000)

df_big.shape


# In[11]:


df_big = df_big.sample(frac=1, random_state=42).reset_index(drop=True)
df_big.to_csv("final_cleaned_dataset.csv", index=False)


# In[ ]:




