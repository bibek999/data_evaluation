#
# auxiliary functions for multiple purposes
#
import pathlib

class foo():
    '''
        Multi-purpose void class
        Args:
            **coeff : dictionary with arguments (not mandatory)
            
        Returns
            Instance of class "foo" with attributes as in **coeff
    '''
    def __init__(self, **coeff):
        for k in coeff.keys():
            self.__setattr__(k, coeff[k])
            
    def __str__(self):
        S = ['{0}={1}'.format(k, str(self.__getattribute__(k))) for k in self.__dict__.keys()]
        return ';'.join(S)
        
    def __add__(self, t_foo):
        for k in t_foo.__dict__.keys():
            self.__setattr__(k, t_foo.__getattribute__(k))
        return self
        

def __str2list__(S):
    for c in '(', ')', '[', ']':
        S = S.replace(c, '')
    return [__numtype__(s.strip()) for s in S.split(',')]
    
def str_to_bool(s):
    if s.lower() == 'true':
        return True
    else:
        return False


def strToFloat(s):
    """
    Converts string to float value, returns None if string invalid
    """
    s = s.replace(',', '.')
    try:
        return float(s)
    except:
        return None
        
def strToInteger(s):
    """
    Converts string to integer value, returns None if string invalid
    """
    try:
        return int(s)
    except:
        return None
        
def __numtype__(s):
    try:
        return int(s)
    except:
        try:
            return float(s)
        except:
            return s

def line2foo(line, convert = False):
    '''
        reverse-function to s = str(foo) --> s = line2foo(s)
        param line: string, comma-separated entries
        return foo-object
        if convert == True:
           strings like True/False or looking like a number are converted to boolean/int/float etc
    '''
    res = foo()
    for entry in [ s.strip() for s in line.split(';') ]:
        k, v = [e.strip() for e in entry.split('=')]
        if v.startswith('(') or v.startswith('['):
            res.__setattr__(k, __str2list__(v))
        else:
            res.__setattr__(k, v)
            
    if convert == True:
        for k, v in res.__dict__.items():
            if type(v) == list:
                for element in v:
                    element = __numtype__( element )
            else:
                if v.lower() == 'true':
                    v = True
                elif v.lower() == 'false':
                    v = False
                else:
                    v = __numtype__(v)
            res.__setattr__(k, v)
    return res        

        
class orderedlist(list):
    '''
        provides list object with unique elements
    '''
    def add(self, value):
        for index, v in enumerate(self):
            if v == value:
                return index, False
        self.append(value)
        return len(self)-1, True          
        

def getLastElement(X):
    ''' 
    auxiliary function: returns final element of a vector without removing as with "pop"
    '''
    return X[len(X)-1]

def getDateStr(ctime=False):
    '''
        Function time_stamp, no argument
        Returns formatted date-string YYYY-MM-DD of current date
    '''
    from datetime import datetime as DT    
    if ctime == False:
        return DT.today().strftime('%Y-%m-%d')
    else:
        return DT.today().strftime('%Y-%m-%d %H:%M:%S')
        

        
        
def sortByAttribute(t_data, t_key, t_reverse=False):
    '''
    Function 
    
        Sort list by attribute and ignore entries, where attribute is not provided
        Args:
            t_data : list
            t_key : string, sort - criterion
            t_reverse : boolean (defaults to False), up-down sort
    '''
    sorted = []
    unsorted = []
    for d in t_data:
        try:
            d.__getattribute__(t_key)   # check, whether attribute is accessible
            sorted.append(d)
        except:
            unsorted.append(d)          # ... or keep entry unsorted
            
    sorted.sort(key = lambda x: x.__getattribute__(t_key) , reverse = t_reverse)
    
    return sorted + unsorted           
        
        



def separatePathFileExtension(t_fileobject):
    '''
        Args:
            posix filename
        Returns:
            path, filename, extension
    '''

    if type(t_fileobject) == pathlib.PosixPath:
        pfn = str(t_fileobject)
    else:
        pfn = t_fileobject
    
    
    po=pfn.rfind('/')+1
    pdot=pfn.rfind('.')+1
    if pdot!=-1:
        ext=pfn[pdot:]
    else:
        ext=None
    return pfn[:po], pfn[po:], ext        


def stripLine(t_line, marker= '#'):
    index = t_line.find(marker)
    if index == -1:
        return t_line.strip()           # lines without match of the marker: only remove line feed
    else:
        return t_line[:index].strip()   # lines with marker are truncated


def __posixpath__(t_fileobject):
    if type(t_fileobject) == pathlib.PosixPath:
        return t_fileobject
    else:
        return pathlib.Path(t_fileobject)
    

def getStrippedContent(t_fileobject):
    '''
        Function removes empty lines and comments    
        @param t_file_object  (posix file path)
        @return nested object; .ok=True/False, .lines=[]
    '''
    F = __posixpath__(t_fileobject)
    
    try:
        fh = F.open('r')
    except:
        return foo(ok=False, message='file {0} not found'.format(str(F)))
    
    res=foo(lines=[])
    for raw in fh.readlines():
        raw = stripLine(raw)        # remove comments
        if len(raw.strip())<1:      # omit empty lines:
            continue
        res.lines.append(raw)
    fh.close()
    res.ok = True
    return res
    
    
def readCoeff(t_fileobject):
    '''
        Function reads coefficients from csv or text file
        @param t_file_object (posix file path)
        @returns dictionary
    '''    
    
    F = __posixpath__(t_fileobject)    
    
    content = getStrippedContent(F)
    if content.ok == False:
        return content
    
    if str(F).endswith('.csv'):
        sep = ';'
    else:
        sep = '='
    
    res = { }
    for line in content.lines:
        try:
            k, val = [ e.lower().strip() for e in line.split(sep) ]
            res[k] = float(val)
        except:
            pass
    return res
    
        
def writeCoeff(t_fileobject, coeff):
    '''
        Function writes coefficients from dictionary to csv or text file
        @param t_file_object (posix file path)
        @coeff dictionary
    '''       
        
    F = __posixpath__(t_fileobject)        
           
    if str(F).endswith('.csv'):
        sep = ';'
    else:
        sep = '='
        
    try:
        fh = F.open('w')
    except:
        return foo(ok = False, message = 'could not write file ' + str(F))
    for k in coeff.keys():
        fh.write( k + sep + str(coeff[k]) + '\n')
    fh.close()
    return foo(ok = True)
    
    
def writeIni(t_fileobject, settings):
    """ writes dictionary to file """
    
    F = __posixpath__(t_fileobject)
    
    try:
        fh = F.open('w')
    except:
        return foo(ok = False, message = 'could not write file ' + str(F))
    
    for k in settings.keys():
        fh.write( k + '=' + str(settings[k]) + '\n')
    fh.close()
    return foo(ok = True)


def readIni(t_fileobject):
    """ returns dictionary """
    
    F = __posixpath__(t_fileobject)    
    
    content = getStrippedContent(F)
    if content.ok == False:
        return content    
    
    res = { }

    for line in content.lines:
        try:
            entries = [e.strip() for e in line.strip().split('=')]
            key, value = entries
            res[key] = value
            if value == 'True':
               res[key] = True
            if value == 'False':
               res[key] = False
            if value.isnumeric():
                res[key] = int(value)
        except:
            pass
    return res    


def readCSVwithHeader(t_fileobject):
    '''
        Function reads csv file with header
        @param t_fileobject posix file path or string
        @return nested object ok/false/message and content (list)
    '''
    F = __posixpath__(t_fileobject) 
    content = getStrippedContent(F)
    if content.ok == False:
        return content
    
    if len(content.lines) == 0:
        return foo(ok = False, message = 'empty file' )
        
        
    header_line = content.lines.pop(0)
    header = [ ]
    
    for entry in header_line.split(';'):
        estrip = entry.strip()
        if estrip != '':
            header.append(estrip)
    
    
    data = []
    for line in content.lines:
        elements = [ __numtype__(s.strip()) for s in line.split(';') ]
        row = { }
        for col, entry in enumerate(header):
            row [entry] = elements[col]
        data.append(foo(**row))
    
    if len(data) > 0:
        return foo(ok = True, header = header, data = data)
    else:
        return foo(ok = False, message = 'no valid data rows' )

from math import log, exp

def lin_interpol(x0, x1, y0, y1, x):
    '''
        params x0, x1, y0, y1, x
    '''
    return y0 + ( x-x0 ) / ( x1-x0 ) * ( y1-y0 )
    
def log_interpol(x0, x1, y0, y1, x):
    '''
        params x0, x1, y0, y1, x
    '''
    lx  = log( x )
    lx0 = log( x0 )
    lx1 = log( x1 )
    ly0 = log( y0 )
    ly1 = log( y1 )

    return exp( lin_interpol( lx0, lx1, ly0, ly1, lx) )           
        
    
    
def flexibleSplit(dim, line, sep = ';' ):
    '''
    flexiSplit provides "perl-style" split of input line to target values
            a, b, c = split(/$sep/, $line)
    if dim < dimension of splitted line, entries are ignored
    if dim > dimension of splitted line, args are set to None
    
    params
        args: list (target values)
        line: text (string)
        sep:  separator, defaults = semicolon
    '''
    entries = [e.strip() for e in line.split(sep)]
    res = []
    for index in range(dim):
        try:
            res.append( entries[index] )
        except:
            res.append( None ) 
    return res
    
    
#
# runge-kutta integration without using numpy
#

class vector():                             # 1-D vector
    def __init__(self, X):
        self.X=X
        self.len=len(X)
        
    def __len__(self):                      
        return len(self.X)
        
    def __checkLength__(self, a):           # exception is raised when trying to add vectors of different size
        if len(a)!=self.len:
            raise Exception('different length of vectors')
    
    def __getitem__(self, j):               # necessary for subscription []
        return self.X[j]
        
    def __mul__(self, a):                   # multiplication with scalar
        if type(a)==int or type(a)==float:
            return vector([a*x for x in self.X])
    
    def __add__(self, a):                   # vector addition
        self.__checkLength__(a)
        return vector([self.X[j] + a[j] for j in range(self.len)])

    def __str__(self):                      # simple output (for debug purposes)
        return '\n'.join([str(x) for x in self.X])
            

def rungekutta(derivs, y0, t):
    yout = [vector(y0)]
    y=vector(y0)

    for i in range(len(t)-1):

        thist = t[i]
        dt = t[i+1] - thist
        dt2 = dt/2.0
        dt6 = dt/6.0

        k1 = vector(derivs(y, thist))        
        k2 = vector(derivs(y + k1*dt2, thist+dt2))
        k3 = vector(derivs(y + k2*dt2, thist+dt2))
        k4 = vector(derivs(y + k3*dt, thist+dt))
        y = y + (k1 + k2*2 + k3*2 + k4)*dt6
        yout.append(y)
    return yout
