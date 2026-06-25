from worker.message import Message


def process(message: Message) -> None:
    print(message.body)
