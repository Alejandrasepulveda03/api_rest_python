
import requests 

#Urls +=
url = "https://jsonplaceholder.typicode.com/users"
url += "?username=Kamren&id=5" 
response = requests.get(url) 

print(response.text)

#Parametros en un diccionario y url la dejamos normal
url = "https://jsonplaceholder.typicode.com/users" 
querystring = {"name":"Clementina DuBuque"} 
response = requests.get(url, params=querystring) 

print(response.text)

response = "https://api.openweathermap.org/data/2.5/weather?q=Madrid,es" 

