import http.client

conn = http.client.HTTPSConnection("open-weather13.p.rapidapi.com")



headers = {
    'x-rapidapi-key': "5943420ebcmshaace71864edae33p155b61jsnd912ab288409",
    'x-rapidapi-host': "open-weather13.p.rapidapi.com"
}

conn.request("GET", "/city?city=new%20york&lang=EN", headers=headers)

res = conn.getresponse()
data = res.read()

print(data.decode("utf-8"))