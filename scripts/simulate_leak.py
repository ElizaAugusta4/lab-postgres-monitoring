"""
Simulador de um incidente classico de banco de dados: trafego normal +
um "bug" que abre transacoes e nao fecha (idle in transaction).

Uso:
    python simulate_leak.py --host <ip> --password <senha_postgres>

Duas coisas rodam em paralelo:
  1. trafego_normal(): fica fazendo UPDATE normais na tabela orders,
     como uma aplicacao saudavel faria.
  2. transacao_vazada(): a cada N segundos, abre uma NOVA conexao,
     comeca uma transacao (BEGIN + UPDATE) e NUNCA fecha - fica
     "esquecida" ali, simulando um bug real de gerenciamento de conexao
     (por exemplo: uma excecao nao tratada que pula o commit/rollback).

Isso deve reproduzir, no seu proprio Grafana, os sintomas classicos desse
tipo de vazamento: idle in transaction subindo, autovacuum parando, CPU
subindo aos poucos ao longo do tempo.
"""

import argparse
import random
import threading
import time

import psycopg2


def trafego_normal(conn_info: dict, stop_event: threading.Event) -> None:
    """Trafego saudavel: conecta, atualiza, comita, repete."""
    conn = psycopg2.connect(**conn_info)
    conn.autocommit = True
    cur = conn.cursor()
    while not stop_event.is_set():
        order_id = random.randint(1, 100_000)
        novo_status = random.randint(0, 5)
        cur.execute(
            "UPDATE orders SET status = %s, updated_at = now() WHERE id = %s",
            (novo_status, order_id),
        )
        time.sleep(0.05)
    cur.close()
    conn.close()


def transacao_vazada(conn_info: dict, leak_interval: int, leak_duration: int, stop_event: threading.Event) -> None:
    """
    A cada `leak_interval` segundos, abre uma transacao e a deixa presa
    por `leak_duration` segundos antes de finalmente fechar (ou nem
    fechar, se voce quiser deixar ainda mais realista/pior).
    """
    leaked_connections = []

    while not stop_event.is_set():
        conn = psycopg2.connect(**conn_info)
        conn.autocommit = False
        cur = conn.cursor()
        order_id = random.randint(1, 100_000)
        cur.execute(
            "UPDATE orders SET status = 9 WHERE id = %s",
            (order_id,),
        )
        # Repare: nao damos commit nem rollback aqui - a transacao fica
        # pendurada (idle in transaction) ate o timer abaixo decidir
        # o que fazer com ela.
        print("[LEAK] Transacao aberta e NAO fechada (pid backend: veja pg_stat_activity)")
        leaked_connections.append((conn, cur, time.time()))

        # Fecha transacoes que ja passaram do tempo configurado
        ainda_presas = []
        for c, cu, opened_at in leaked_connections:
            if time.time() - opened_at > leak_duration:
                try:
                    c.rollback()  # simula a conexao finalmente "morrendo"
                    cu.close()
                    c.close()
                    print("[LEAK] Uma transacao presa finalmente foi fechada")
                except Exception:
                    pass
            else:
                ainda_presas.append((c, cu, opened_at))
        leaked_connections = ainda_presas

        time.sleep(leak_interval)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, help="IP publico da instancia Cloud SQL")
    parser.add_argument("--user", default="postgres", help="Usuario (default: postgres, so pro lab)")
    parser.add_argument("--password", required=True)
    parser.add_argument("--dbname", default="labdb")
    parser.add_argument("--leak-interval", type=int, default=20, help="Segundos entre cada nova transacao vazada")
    parser.add_argument("--leak-duration", type=int, default=300, help="Quanto tempo (s) cada transacao fica presa antes de finalmente fechar")
    parser.add_argument("--duration-min", type=int, default=30, help="Por quantos minutos rodar o teste inteiro")
    args = parser.parse_args()

    conn_info = dict(
        host=args.host,
        user=args.user,
        password=args.password,
        dbname=args.dbname,
        sslmode="require",
    )

    stop_event = threading.Event()

    t1 = threading.Thread(target=trafego_normal, args=(conn_info, stop_event), daemon=True)
    t2 = threading.Thread(
        target=transacao_vazada,
        args=(conn_info, args.leak_interval, args.leak_duration, stop_event),
        daemon=True,
    )

    print(f"Iniciando simulacao por {args.duration_min} minutos... (Ctrl+C pra parar antes)")
    t1.start()
    t2.start()

    try:
        time.sleep(args.duration_min * 60)
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        print("Encerrando... (as transacoes ja abertas ainda vao fechar aos poucos)")


if __name__ == "__main__":
    main()
