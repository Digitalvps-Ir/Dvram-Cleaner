"""Native WLAN scan-policy access. Main command only queries current values."""
import ctypes as c,json,uuid
class Policy:
 def __init__(self):
  self.api=c.WinDLL('wlanapi');self.h=c.c_void_p();v=c.c_uint32()
  self.guid=c.create_string_buffer(uuid.UUID('05bc67d7-1c96-4fe9-942c-8dca0ac32594').bytes_le,16)
  self.api.WlanOpenHandle.argtypes=[c.c_uint32,c.c_void_p,c.POINTER(c.c_uint32),c.POINTER(c.c_void_p)]
  self.api.WlanQueryInterface.argtypes=[c.c_void_p,c.c_void_p,c.c_uint32,c.c_void_p,c.POINTER(c.c_uint32),c.POINTER(c.c_void_p),c.POINTER(c.c_uint32)]
  self.api.WlanSetInterface.argtypes=[c.c_void_p,c.c_void_p,c.c_uint32,c.c_uint32,c.c_void_p,c.c_void_p]
  self.api.WlanFreeMemory.argtypes=[c.c_void_p];self.api.WlanCloseHandle.argtypes=[c.c_void_p,c.c_void_p]
  rc=self.api.WlanOpenHandle(2,None,c.byref(v),c.byref(self.h))
  if rc:raise OSError(rc,'WlanOpenHandle')
 def get(self,opcode):
  size=c.c_uint32();ptr=c.c_void_p();kind=c.c_uint32()
  rc=self.api.WlanQueryInterface(self.h,self.guid,opcode,None,c.byref(size),c.byref(ptr),c.byref(kind))
  if rc:raise OSError(rc,'WlanQueryInterface')
  try:
   if size.value!=4:raise RuntimeError('Unexpected WLAN boolean size')
   return bool(c.c_int32.from_address(ptr.value).value)
  finally:self.api.WlanFreeMemory(ptr)
 def set(self,opcode,value):
  if opcode not in (2,3) or type(value) is not bool:raise ValueError('Only explicit scan/streaming booleans are supported')
  v=c.c_int32(value);rc=self.api.WlanSetInterface(self.h,self.guid,opcode,4,c.byref(v),None)
  if rc:raise OSError(rc,'WlanSetInterface')
 def close(self):
  if self.h:self.api.WlanCloseHandle(self.h,None);self.h=c.c_void_p()
if __name__=='__main__':
 policy=Policy()
 try:print(json.dumps({'background_scan_enabled':policy.get(2),'media_streaming_mode':policy.get(3),'read_only':True}))
 finally:policy.close()
