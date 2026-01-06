from argparse import ArgumentParser, SUPPRESS
from ifwAux.Auxiliary import foo

def getArgs(VERSION):
    parser = ArgumentParser(description='HDF5 handler', usage='%(prog)s [options]', epilog='(c) MPA-IfW TU Darmstadt, 2022')
    parser.add_argument('-v', '--version', action='version', version='hdf5-handler, version '+VERSION)
    parser.add_argument('-r', '--read', help='open r/o existing hdf5 file')
    parser.add_argument('-l', '--list', help='list details')    
    parser.add_argument('-c', '--create', help='name of new hdf5 file')
    parser.add_argument('-a', '--append', help = 'append image to existing hdf5 file')
    parser.add_argument('--hash', help = SUPPRESS)    
    parser.add_argument('-H', '--heat', help='parent heat of image to be appended')    
    parser.add_argument('-S', '--specimen',  help='parent specimen of image to be appended')
    parser.add_argument('-d', '--description',  help='short description of image to be appended')
    
    parser.add_argument('--magnification',  help='info on micrograph (not mandatory)')    
    parser.add_argument('--preparation',  help='info on etching agent etc. (not mandatory')    
    
    parser.add_argument('-A', '--author',  help='person who created file or added image')    
    parser.add_argument('--source',  help='info on data source')        
    parser.add_argument('-i', '--input',  help='input file (image or csv/xlsx) or document')
    parser.add_argument('--type', choices = ['crd', 'tensile', 'creep', 'lambda', 'binary'], default='crd', help="type of input data, default 'crd'")    
    parser.add_argument('-f', '--force', action='store_true', help='overwrite existing file')
    parser.add_argument('--data-type-def', help='data type definition file')
    parser.add_argument('--log-file', help=SUPPRESS)    
    
    
    args = parser.parse_args()
    
#
# interdependencies/requirements:
#
# r, c and a : exclusiv or (XOR) required
#

    n=0
    for a in args.read, args.create, args.append:
        if a!=None:
            n+=1
    if n!=1:
        return foo(ok = False, message = 'one of option -r, -c or -a mandatory')
        
        
    if args.read != None:
        return foo(ok=True, read=args.read, data_type_def=args.data_type_def)
                
        
# requirements in create- or append mode:

    if args.read == None:   # when no file is read, mode must be create or append
        if args.input == None:
            return foo(ok=False, message='input file mandatory')
        if args.type != 'binary' and args.author == None:
            return foo(ok=False, message='author mandatory')            
        

# detect type of input file

    #
    # special case: binary file
    
    if args.type == 'binary':
        args.input_type = 'binary'
        
    else:       # detect input type by file extension

        file_extension = args.input[args.input.rfind('.')+1:].lower()
        if file_extension in ['jpg', 'jpeg', 'png', 'tiff']:
            args.input_type = 'image'
        elif file_extension in ['pdf', 'docx', 'odt']:
            args.input_type = 'document'
        else:
            args.input_type = 'experimental_data'


# requirements in append-mode of images:

    if args.append!= None and args.input_type=='image':
        
        if (args.heat!=None and args.specimen!=None) or \
           (args.heat==None and args.specimen==None):
            return foo(ok=False, message='one of option -S or -H mandatory for appending images')
        if args.description==None:
            return foo(ok=False, message='description mandatory')
            
    
    for att in ['magnification', 'preparation']:
        if args.__getattribute__(att) == None:
            args.__setattr__(att, '')

    return foo(ok=True,  **{k:args.__getattribute__(k) for k in args.__dict__.keys()})
    
    

    
    


