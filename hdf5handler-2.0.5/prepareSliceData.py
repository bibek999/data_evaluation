from ifwAux.Auxiliary import foo, sortByAttribute
from pathlib import Path
from argparse import ArgumentParser
from time import time

def getArgs():
    parser = ArgumentParser(description = 'transfer slice data (csv)', usage='%(prog)s [options] ', epilog='(c) MPA-IfW TU Darmstadt, 2025')
    parser.add_argument('-i', '--input-folder', required = True,  help = 'source folder with slice-files')
    parser.add_argument('-o', '--output-file', required = True, help = 'output file')
    
    args = parser.parse_args()
    return foo(folder = Path(args.input_folder), output = args.output_file ) 


LF = '\n'

def __removeLeadingNumbers(s):
    leadingNumbers = ''
    while s.startswith(('0', '1', '2', '3', '4', '5', '6', '7', '8', '9')):
        leadingNumbers += s[0]
        s = s[1:]
    return leadingNumbers, s


def listFiles(directory, mask = '*'):
    res = [ ]    
    try:
        for f in list(directory.glob( mask )):
            fn = f.parts[len(f.parts)-1]            
            tdspec, sec, li, n = fn.split('_')
            td, spec = __removeLeadingNumbers(tdspec)
            

            res.append(foo( file = f, filename = fn.replace('.csv', ''), 
                            specimen = spec, 
                            no = int(n.replace('.csv', '')),
                            test_duration = int(td), 
                            section = sec, light = li ) )
    except:
        pass
        
    return sortByAttribute(res, 'no')



def readFile( f ):
    
    lines = f.open().readlines()
    res = [ ]
    no = 0
    for line in lines:
        try:
            y0, y1 = [int(s) for s in line.split(',')]
            if y0 == 0 and y1 == 0:
                pass
            else:
                no += 1
                res.append(foo(x = no, y_lower = y0,  y_upper = y1))
        except:
            pass
    return res
    

def __unique__(List, entry):
    try:
        List.index(entry)
    except:
        List.append(entry)

def process(args):
    
    t0 = time()
    files = listFiles(args.folder,  '*.csv' )
    specimen = [ ]
    section = [ ]
    light = [ ]
    
    for entry in files:
        __unique__(specimen, entry.specimen)
        __unique__(section, entry.section)
        __unique__(light, entry.light)
        
    if ( len(specimen) != 1 or len(light) != 1 ):
        print('invalid entries, {0}, {1}'.format(str(specimen), str(light)))
        return
        
        
    if len(section) == 2:
        try:
            section.index('top')
            section.index('bottom')
            section = ['top', 'bottom']
        except:
            print('sections {0} and {1} not identified'.format(section[0], section[1]))
    
    
    output = [ ]
    index_by_section = { }
    for index, sec in enumerate(section):
        index_by_section[sec] = str(index)
        output.append(foo(data_type = 'image_series', specimen = specimen[0], 
                          section = index,  light = light[0], 
                          test_duration = files[0].test_duration))
                          
                          
    max_length = [ 0 for s in section ]
                          
    for entry in files:
        data = readFile( entry.file)
        for d in data:
            sec_index = int(index_by_section[entry.section])
            if d.x > max_length[sec_index]:
                max_length[sec_index] = d.x
            d.filename = entry.filename.replace('_Loff', '').replace(entry.section, index_by_section[entry.section])
            d.rotation_angle = (entry.no - 1) * 10
            d.data_type = 'slice'
            output.append(d)
        
    fh = open(args.output, 'w')
    for line in output:
        fh.write(str(line) + LF)
    fh.close()
    t1 = time()
    print('elapsed: {0} s'.format(format(t1 - t0, '2.2f')))
    print('')
    if len(section) == 2:
        sout = ', '.join( ['{0} ({1}):{2}'.format(section[index], str(index), str(maxl)) for index, maxl in enumerate(max_length) ] )
        print('section length = ' + sout)
        
    print("finished")
    

    
        
    
commandline_args = getArgs()
process(commandline_args)


    
