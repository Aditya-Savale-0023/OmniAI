from vanna.remote import VannaDefault
import pandas as pd

api_key = "c135ea3ad82c4ffe9a8b82aa4f33f228"
vanna_model_name = "ingres_model"
vn = VannaDefault(model=vanna_model_name, api_key=api_key)

df = vn.get_training_data()
for id_ in df["id"].tolist():
    print("id number - ",id_)
    vn.remove_training_data(id=id_)
