from greetings.en import TEMPLATE


def greet(name):
    return TEMPLATE.format(name=name)
