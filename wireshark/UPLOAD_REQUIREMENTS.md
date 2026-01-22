# Upload Requirements Analysis

## Summary

**YES, you can send G-code directly to the upload endpoint without authentication or sequence numbers!**

## Key Findings

### test1.pcapng Analysis
- **Upload Request**: POST to `192.168.48.102:80/upload`
- **Authentication**: ❌ **NONE REQUIRED**
- **Session Cookie**: ❌ **NONE REQUIRED**
- **Token**: ❌ **NONE REQUIRED**
- **Sequence Numbers**: ❌ **NONE FOUND**
- **Pre-requests**: There were 3 requests before upload, but they were to different endpoints:
  1. POST `/kvenjoyweb/cgi_bin` (external server, with JSESSIONID)
  2. GET to Microsoft Edge time service (unrelated)
  3. POST `/kvenjoyweb/drawsoftapp` (external server, with token)
  
  **However, the `/upload` endpoint itself requires NO authentication!**

### test2.pcapng Analysis
- **Upload Request**: POST to `192.168.48.102:80/upload`
- **Authentication**: ❌ **NONE REQUIRED**
- **Session Cookie**: ❌ **NONE REQUIRED**
- **Token**: ❌ **NONE REQUIRED**
- **Sequence Numbers**: ❌ **NONE FOUND**
- **Pre-requests**: **NONE** - Upload was sent directly!

## Upload Request Format

### Required Headers
```
POST /upload HTTP/1.1
Host: 192.168.48.102:80
Content-Type: multipart/form-data; boundary=<random_boundary>
Content-Length: <calculated_length>
User-Agent: Apache-HttpClient/4.5.8 (Java/1.8.0_152)
Connection: Keep-Alive
Accept-Encoding: gzip,deflate
```

### Multipart Form Data Structure

The upload uses multipart/form-data with the following parts:

#### Part 1: Clear Parameter
```
Content-Disposition: form-data; name="clear"
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

/
```

#### Part 2: Path Parameter (optional, may be empty)
```
Content-Disposition: form-data; name="path"
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

<empty or path value>
```

#### Part 3: G-code File
```
Content-Disposition: form-data; name="myfile[]"; filename="/7"
Content-Type: multipart/form-data; charset=ISO-8859-1
Content-Transfer-Encoding: binary

<G-code content here>
```

## Important Notes

1. **No Authentication Required**: The `/upload` endpoint at `192.168.48.102:80` does NOT require:
   - Cookies
   - Tokens
   - Session IDs
   - Authorization headers

2. **No Sequence Numbers**: There are no sequence numbers, request IDs, or transaction IDs that need to be maintained.

3. **Boundary is Random**: Each request uses a different multipart boundary (e.g., `s97gelidXkn_fqcr8E51VMaRRp5X5K`, `DXTav1bPm0f0wcxwsqcgq6aGymgfSB`). You can generate any random boundary string.

4. **Filename Can Vary**: The filename in the multipart form (`/7`, `/9`) appears to be arbitrary.

5. **Direct Upload Works**: In `test2.pcapng`, the upload was sent directly without any prior requests, confirming that no handshake or initialization is required.

## How to Send G-code

You can send G-code directly by:

1. Creating a multipart/form-data POST request to `http://192.168.48.102/upload`
2. Including the three form parts:
   - `clear` = `/`
   - `path` = (empty or any value)
   - `myfile[]` = your G-code content
3. Using any random boundary string
4. Setting appropriate Content-Type and Content-Length headers

**No authentication, session, or sequence management needed!**

## Example Request Structure

```http
POST /upload HTTP/1.1
Host: 192.168.48.102:80
Content-Type: multipart/form-data; boundary=YourRandomBoundary123
Content-Length: <calculated>
User-Agent: Apache-HttpClient/4.5.8 (Java/1.8.0_152)

--YourRandomBoundary123
Content-Disposition: form-data; name="clear"
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

/
--YourRandomBoundary123
Content-Disposition: form-data; name="path"
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

--YourRandomBoundary123
Content-Disposition: form-data; name="myfile[]"; filename="/1"
Content-Type: multipart/form-data; charset=ISO-8859-1
Content-Transfer-Encoding: binary

G21
G90
G1 E0.0F6000
G0X133.110Y145.836F6000
...your G-code here...
--YourRandomBoundary123--
```
