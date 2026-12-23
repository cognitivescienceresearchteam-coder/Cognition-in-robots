
import socket

HOST = "127.0.0.1"
PORT = 5000

def decide(raw_sensors):

    # Convert Webots readings into approximate distances.
    distances = [
        5.0 * (1.0 - value / 1024.0)
        for value in raw_sensors
    ]

    print("Distances:", [
        round(d, 2) for d in distances
    ])

    # Safe initial test: remain stationary.
    return 0.0, 0.0


server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

server.bind((HOST, PORT))
server.listen(1)

print("Waiting for Pioneer...")

connection, address = server.accept()
print("Connected:", address)

try:
    with connection:
        reader = connection.makefile("r")

        for line in reader:
            raw_sensors = [
                float(x) for x in line.strip().split(",")
            ]

            if len(raw_sensors) != 16:
                continue

            left, right = decide(raw_sensors)

            response = f"{left} {right}\n"
            connection.sendall(response.encode())

finally:
    server.close()
