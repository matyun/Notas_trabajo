#!/usr/bin/python3
import asyncio
import aiodns
import time
from concurrent.futures import ThreadPoolExecutor
from typing import List, Dict
from config.dnsbl import list_dnsbl_blacklist

async def verificar_ip_dnsbl(ip: str, dnsbl: str, company: str, resolver: aiodns.DNSResolver) -> Dict[str, str]:
    ip_inversa = '.'.join(reversed(ip.split('.')))
    query = "{}.{}".format(ip_inversa,dnsbl)
    try:
        await resolver.query(query, 'A')
        return {"dnsbl": dnsbl, "company": company, "status": "listed"}
    except aiodns.error.DNSError as e:
        if e.args[0] == 4:
            return {"dnsbl": dnsbl, "company": company, "status": "not_listed"}
        else:
            return {"dnsbl": dnsbl, "status": "error: {}".format(str(e))}

async def verificar_all_ips_dnsbl(ip: str, dnsbl_list: List[Dict[str, str]]) -> List[Dict[str, str]]:
    resolver = aiodns.DNSResolver()
    tarea = [verificar_ip_dnsbl(ip, dnsbl_info['dnsbl'], dnsbl_info['company'], resolver) for dnsbl_info in dnsbl_list]
    return await asyncio.gather(*tarea)

async def main(ip_to_check: str):
    start_time = time.time()
    results = await verificar_all_ips_dnsbl(ip_to_check, list_dnsbl_blacklist)
    listed_count = 0
    lista_blacklist = []
    lista_blacklis_2 = []
    with ThreadPoolExecutor() as executor:
        for result in results:
            if result['status'] == 'listed':
                listed_count += 1
                print(f"{ip_to_check} está listada en {result['dnsbl']}")
                lista_blacklis_2.append(result['company'])
                try:
                    lista_blacklist.append(result['company'])
                except:
                    print("Error al implementar el cambio")
            
            elif 'error' in result['status']:
                print(f"Error al chequear {result['dnsbl']}: {result['status']}")

    if len(lista_blacklist) > 0:
        print("Lista blacklist: ",lista_blacklist)
        end_time = time.time()
        print(f"\nResumen para {ip_to_check}:")
        print(f"Listada en {listed_count} de {len(list_dnsbl_blacklist)} DNSBL")
        print(f"Tiempo total de ejecución: {end_time - start_time:.2f} segundos")
        return lista_blacklis_2
    else:
        end_time = time.time()
        print(f"\nResumen para {ip_to_check}:")
        print(f"Listada en {listed_count} de {len(list_dnsbl_blacklist)} DNSBL")
        print(f"Tiempo total de ejecución: {end_time - start_time:.2f} segundos")
        return lista_blacklis_2

def inicio():
    ip_to_check = input("Ingrese la IP a verificar: ")
    resultado = asyncio.run(main(ip_to_check))
    print(resultado)
    
inicio()