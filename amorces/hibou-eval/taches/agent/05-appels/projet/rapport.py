from messages.envoi import suivants


def resume():
    urgents = sum(1 for _, _, u in suivants() if u)
    return f"{len(suivants())} messages, dont {urgents} urgents"
