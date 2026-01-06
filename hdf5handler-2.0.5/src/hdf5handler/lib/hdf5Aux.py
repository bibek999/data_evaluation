#
# auxiliary functions for handling of hdf5_files
# and import of csv/excel files
#

from base64 import b64encode, b64decode
from ifwAux.Auxiliary import foo, getStrippedContent, separatePathFileExtension, stripLine
from math import isnan
            
def key_value(t_s):
    '''
        Function to split entries by '=' and remove leading or trailing spaces
        @param t_s input line (string)
        @return key, value (strings) or None, if not successful
    '''
    key_value=[e.strip() for e in t_s.split('=')]
    try:
        key, value = key_value
        return key, value
    except:
        return None


def getTableDefinition(t_fn):
    '''
        read text file with table definition
        
        @param t_fn filename (string)
        @return table name, 'title', storage location and column definition
        @rtype foo-type (nested attributes)
        @exception ValueError file not readable, wrong keywords or wrong syntax
    '''    
    
    RAW = getStrippedContent(t_fn)
    if RAW.ok == False:
        raise ValueError(RAW.message)
    
    res = foo( columns = { 'id' : 'integer' }, column_names = ['id'],  mandatory = [ ] )
    for raw in RAW.lines:
        
#
#  separate parts before and after equal sign
#
        try:
            arg_1,  value = key_value(raw)
        except:
            raise ValueError ('syntax error in line '+raw)
            
#
#  check whether arg_1 consists of one or two parts, which are separated by white space
#
        
        part_1 = [e.strip() for e in arg_1.split()]
        if len(part_1) == 1:
            key = part_1[0]
        elif len(part_1) == 2:
            key, column = part_1
        else:
            raise ValueError ('syntax error in line '+raw)
            
        try:
            ['table', 'title', 'location', 'column', 'primary_key', 'standard', 'release', 'mandatory'].index(key)
        except:
            raise ValueError ('file {0}: keyword {1} not allowed'.format(str(t_fn), key))
        
        if key == 'column':
            if column != 'id':
                res.columns[column] = value
                res.column_names.append(column)
                
        elif key == 'mandatory':
            for entry in [ e.strip() for e in value.split(',') ]:
                res.mandatory.append( [ foo(key = e.strip()) for e in entry.split('||') ] )
            
        else:
            res.__setattr__(key, value)
            
    try:
        res.primary_key
        
    except:
        res.primary_key='id'       # if primary not defined, set id as default
 
#
# data data type (numeric/non-numeric) for mandatory elements
#
    for group in res.mandatory:
        for element in group:
            element.__setattr__('type', res.columns[element.key])
 
#
#   add filename (without path) as attribute
#
    _, filename, _ = separatePathFileExtension(t_fn)
    
    res.data_type_definition_file = filename
    
    return res


    
class AuxThesaurus():
    def __init__(self, t_file_object):
        '''
            Constructor
            
            @param t_filename : text file with thesaurus dictionary
            @exception ValueError is raised file not found
            
            if successful, self.dic is a dictionary with keywords and list of alias names
        '''
        strip=getStrippedContent(t_file_object)        # remove comments and empty lines
        if strip.ok==False:
            raise ValueError(strip.message)
        
        self.dic={}
        for raw in strip.lines:
            try:
                k, v = key_value(raw)
            except:
                raise ValueError ('syntax error in line '+raw)
            
            alias=[]
            for entry in [s.strip() for s in v.split(';')]:
                if len(entry)>0:
                    alias.append(entry)                
            self.dic[k]=alias
            
            
    def getKey(self, t_entry):
        '''
            Public getKey translates entry to keyword or returns None, if no match found
        
            @param t_entry : input string

        '''
        lo=t_entry.lower()                      # ignore case of argument
        lo=stripLine(lo, marker= '(')           # ignore any content after first round bracket
        lo=stripLine(lo, marker= '[')           # ignore any content after first square bracket
        for k in self.dic.keys():               # iterate through keys ...
            try:
                self.dic[k].index(lo)           # and check if t_entry is within list of aliases
                return k                        # return keyword
            except:
                pass
        return None                             # return None if no successful translation
    
def bin2base64(t_binary_content):
    s = b64encode(t_binary_content).decode('utf8')
    return s
    
def split_text_128(t_text):
    N=128
    nFull=len(t_text) // N
    nRest=len(t_text) % N
    lines=[]
    for j in range(nFull):
        lines.append( (t_text[ j*N:(j+1)*N ], ) )           # return tuples with one element
    lines.append( ( t_text[ nFull*N:nFull*N+nRest ], ) )
    return lines    
    
def binary2TableData(t_binary_content):
    return split_text_128 ( bin2base64(t_binary_content) )
    

def readBinaryFile(t_filename):
    '''
        read binary file
        
        @param t_filename (string)
        @return nest object with ok-flag, message and binary data, if successful
    '''
    try:
        return foo(ok=True, binary_data = open(t_filename, 'rb').read() )
    except:
        return foo(ok=False, message='binary file not read')
        
def readBinBatchFile(t_filename):
    content = getStrippedContent(t_filename)
    if content.ok == False:
        return content.message
    
    res = foo( files = [] )
    for line in content.lines:
        try:
            sf,  ha,  of,  au = [e.strip() for e in line.split(';')]
            res.files.append( foo(source_folder = sf, hash = ha, original_filename = of, author = au) )
        except:
            pass
    res.ok = True
    return res
        
    
def getDataTypeDefinition(t_file_object):
    try:
        fh=t_file_object.open('r')
    except:
        raise ValueError ('data-type definition file {0} not accessible'.format(str(t_file_object)))
    lines=fh.readlines()
    fh.close()
    res={}
    for line in lines:
        try:
            key, val = line.strip().split('=')
            res[key.strip()]=val.strip()
        except:
            pass
    return res


class checkMandatory:
    def __init__(self, t_mandatory):
        '''
            t_mandatory: list of groups (list)
                at least one element per group must exist for successful parsing test
        '''
        self.mandatory = t_mandatory
        
    def test(self, t_test):
        '''
            t_test: Dictionary
            returns True or False
        '''
        for group in self.mandatory:
            if self.__testGroup__(group, t_test) == False:
                return False
        return True        
        
    def __testGroup__(self, group, t_test):
        for el in group:
            try:
                val = t_test[el.key]
                if el.type in ('double', 'float', 'integer'):
                    if ( not isnan(float(val)) ):   
                        if float(val) != 0:
                            return True
                elif el.type.startswith('text'):
                    if val != '':
                        return True
            except:
                pass
        return False

