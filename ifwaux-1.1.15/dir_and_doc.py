#! /usr/bin/python

def listContent():

    import src.Auxiliary as content
    for module in dir(content):
        if module.startswith('_') or module in ['exp', 'np', 'log', 'rk4']:
            pass
        else:
            doc = content.__getattribute__(module).__doc__
            if doc != None:
                print(module + ' ' + doc)

listContent()
